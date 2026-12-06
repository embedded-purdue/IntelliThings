"""Build prompts, run the bounded model/tool interaction, and validate summaries."""

import asyncio
from contextlib import AsyncExitStack
import hashlib
import json
import yaml

from agent.integrations.openrouter import complete
from agent.integrations.home_assistant import connect
from agent.controls import Controller, context_entities
from agent.response import parse_response, response_schema
from agent.rooms import discover_rooms, room_key
from agent.integrations.mqtt import load_nodes
from agent.storage import timestamp


async def infer(snapshot, output_dir, prompt_file, api_key, model, timeout, max_tokens,
                mcp_url=None, ha_token=None):
    """Return validated summaries and their persistence record; propagate failures.

    Controls journal their own actions to output_dir before/after execution so
    an action is still recorded if the final model response fails.
    """
    prompt = prompt_file.read_text(encoding="utf-8").strip()
    if not prompt:
        raise ValueError("Prompt file is empty")
    if not snapshot.get("context", "").strip():
        raise ValueError("Collected context is empty")
    rooms = discover_rooms(snapshot["context"], load_nodes().values())
    observations = {key: [] for key in rooms}
    for entity in context_entities(snapshot['context']):
        if (not isinstance(entity, dict) or entity.get('domain') not in ('sensor', 'binary_sensor')
                or entity.get('state') in ('unknown', 'unavailable', None)):
            continue
        areas = entity.get('areas') or []
        for area in ([areas] if isinstance(areas, str) else areas):
            key = room_key(area)
            if key in observations:
                observations[key].append(entity)
    schema = response_schema(rooms)
    async with asyncio.timeout(timeout), AsyncExitStack() as stack:
        controller = None
        if mcp_url:
            session = await stack.enter_async_context(connect(mcp_url, ha_token, timeout))
            controller = Controller(session, output_dir)
            await controller.discover(snapshot)
        model_context = snapshot['context']
        if controller and controller.inventory.get('mode') == 'intent_only':
            # Demo observations take precedence over disconnected legacy nodes.
            # Keep the original snapshot on disk; remove only unavailable legacy
            # IntelliThings sensors from the model's duplicate observation list.
            entities = context_entities(model_context)
            usable_demo_areas = set()
            for entity in entities:
                if ('IntelliThings Demo ' in str(entity.get('names', ''))
                        and entity.get('state') not in ('unknown', 'unavailable', None)):
                    areas = entity.get('areas') or []
                    usable_demo_areas.update([areas] if isinstance(areas, str) else areas)
            filtered = []
            for entity in entities:
                name = str(entity.get('names', ''))
                areas = entity.get('areas') or []
                areas = [areas] if isinstance(areas, str) else areas
                legacy_missing = (name.startswith('IntelliThings ')
                    and not name.startswith('IntelliThings Demo ')
                    and entity.get('state') in ('unknown', 'unavailable')
                    and any(area in usable_demo_areas for area in areas))
                if not legacy_missing:
                    filtered.append(entity)
            model_context = 'Live Context (available demo observations preferred):\n' + yaml.safe_dump(filtered)
        messages = [
            {"role": "system", "content": prompt},
            {"role": "user", "content": json.dumps({
                "fetched_at": snapshot["fetched_at"],
                "context": model_context,
                "room_inventory": rooms,
                "available_observations_by_room": observations,
                "actuator_inventory": controller.inventory if controller else {},
            }, ensure_ascii=False)},
        ]
        tools = controller.tools if controller else []
        result = await complete(api_key, model, messages, timeout, max_tokens,
            response_schema=schema, tools=tools)
        requests = [{"response_id": result.get("response_id"), "usage": result.get("usage")}]
        if result.get("tool_calls"):
            calls = result["tool_calls"]
            if len(calls) != 1:
                raise ValueError("Only one tool call per cycle is supported")
            messages.append(result["message"])
            outcome = await controller.execute(calls[0])
            messages.append({"role": "tool", "tool_call_id": calls[0]["id"],
                             "content": json.dumps(outcome)})
            result = await complete(api_key, model, messages, timeout, max_tokens,
                response_schema=schema, tools=tools, tool_choice="none")
            requests.append({"response_id": result.get("response_id"), "usage": result.get("usage")})
    recommendation = parse_response(result["content"], rooms)
    generated_at = timestamp()
    record = {
        "schema_version": 6,
        "room_inventory": rooms,
        "generated_at": generated_at,
        "input_fetched_at": snapshot["fetched_at"],
        "requested_model": model,
        "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        **result,
        "recommendation": recommendation.model_dump(),
        "requests": requests,
        "actions": controller.actions if controller else [],
    }
    return recommendation, record
