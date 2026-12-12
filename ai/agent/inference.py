"""Build prompts, run the bounded model/tool interaction, and validate summaries."""

import asyncio
from contextlib import AsyncExitStack
import hashlib
import json
from pathlib import Path
import yaml
from agent import demo_state

from agent.integrations.openrouter import complete
from agent.integrations.genai import complete as complete_genai
from agent.integrations.home_assistant import connect
from agent.controls import Controller, context_entities
from agent.response import parse_response, response_schema
from agent.rooms import discover_rooms, room_key
from agent.integrations.mqtt import load_nodes
from agent.storage import timestamp, write_json


async def infer(
    snapshot,
    output_dir,
    prompt_file,
    api_key,
    model,
    timeout,
    max_tokens,
    mcp_url=None,
    ha_token=None,
    *,
    genai_api_key="",
    genai_model="gpt-oss:120b"
):
    """Return validated summaries and their persistence record; propagate failures.

    Controls journal their own actions to output_dir before/after execution so
    an action is still recorded if the final model response fails.
    """
    if "demo_state_id" in snapshot and (
        not snapshot["demo_state_id"]
        or snapshot["demo_state_id"] != demo_state.current_id()
    ):
        raise ValueError("Demo snapshot changed or is unavailable; await a fresh state")
    prompt = prompt_file.read_text(encoding="utf-8").strip()
    if not prompt:
        raise ValueError("Prompt file is empty")
    if not snapshot.get("context", "").strip():
        raise ValueError("Collected context is empty")
    rooms = discover_rooms(snapshot["context"], load_nodes().values())
    observations = {key: [] for key in rooms}
    for entity in context_entities(snapshot["context"]):
        if (
            not isinstance(entity, dict)
            or entity.get("domain") not in ("sensor", "binary_sensor")
            or entity.get("state") in ("unknown", "unavailable", None)
        ):
            continue
        areas = entity.get("areas") or []
        for area in ([areas] if isinstance(areas, str) else areas):
            key = room_key(area)
            if key in observations:
                observations[key].append(entity)
    schema = response_schema(rooms)
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    async with asyncio.timeout_at(deadline), AsyncExitStack() as stack:
        controller = None
        if mcp_url:
            session = await stack.enter_async_context(
                connect(mcp_url, ha_token, timeout)
            )
            controller = Controller(session, output_dir)
            await controller.discover(snapshot)
        demo_mode = bool(snapshot.get("demo_state_id")) or (
            controller is not None and controller.inventory.get("mode") == "intent_only"
        )
        if demo_mode:
            addendum = Path(__file__).resolve().parents[1] / "prompts/demo_mode.txt"
            prompt += "\n\n" + addendum.read_text(encoding="utf-8").strip()
        model_context = snapshot["context"]
        if controller and controller.inventory.get("mode") == "intent_only":
            # Demo observations take precedence over disconnected legacy nodes.
            # Keep the original snapshot on disk; remove only unavailable legacy
            # IntelliThings sensors from the model's duplicate observation list.
            entities = context_entities(model_context)
            usable_demo_areas = set()
            for entity in entities:
                if "IntelliThings Demo " in str(entity.get("names", "")) and entity.get(
                    "state"
                ) not in ("unknown", "unavailable", None):
                    areas = entity.get("areas") or []
                    usable_demo_areas.update(
                        [areas] if isinstance(areas, str) else areas
                    )
            filtered = []
            for entity in entities:
                name = str(entity.get("names", ""))
                # Requested helper values are historical intent, not observations.
                # They are already supplied in the typed control inventory with
                # an explicit requested_for_current_state flag.
                if (
                    entity.get("domain") in ("switch", "select", "number")
                    and "requested changes (intent only)" in name
                ):
                    continue
                areas = entity.get("areas") or []
                areas = [areas] if isinstance(areas, str) else areas
                legacy_missing = (
                    name.startswith("IntelliThings ")
                    and not name.startswith("IntelliThings Demo ")
                    and entity.get("state") in ("unknown", "unavailable")
                    and any(area in usable_demo_areas for area in areas)
                )
                if not legacy_missing:
                    filtered.append(entity)
            model_context = (
                "Live Context (available demo observations preferred):\n"
                + yaml.safe_dump(filtered)
            )
        # Measurements already appear in observations; avoid sending them twice.
        # Keep unassigned household entities in context for the overall assessment.
        if controller and controller.inventory.get("mode") == "intent_only":
            ungrouped = [e for e in filtered if not (
                e.get("domain") in ("sensor", "binary_sensor")
                and e.get("areas") and e.get("state") not in ("unknown", "unavailable", None))]
            model_context = "Household and non-measurement context:\n" + yaml.safe_dump(ungrouped)
        model_inventory = dict(controller.inventory) if controller else {}
        if "requested_state_controls" in model_inventory:
            model_inventory["requested_state_controls"] = [
                {k: v for k, v in c.items() if k not in ("description", "demo_state_id")}
                for c in model_inventory["requested_state_controls"]]
        messages = [
            {"role": "system", "content": prompt},
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "fetched_at": snapshot["fetched_at"],
                        "outdoor_context": snapshot.get("outdoor_context", {}),
                        "context": model_context,
                        "room_inventory": rooms,
                        "available_observations_by_room": observations,
                        "actuator_inventory": (
                            model_inventory
                        ),
                    },
                    ensure_ascii=False,
                ),
            },
        ]
        tools = controller.tools if controller else []
        provider = "genai" if genai_api_key else "openrouter"
        # Bound the whole Purdue phase, leaving time for the paid fallback.
        available = max(0, deadline - loop.time())
        # Tool selection and its summary follow-up share this budget. Keep ten
        # seconds for fallback, rather than cutting Purdue off after 20 seconds.
        reserve = min(10, available / 2)
        genai_deadline = deadline - reserve
        requests = []

        async def request(tool_choice="auto"):
            nonlocal provider
            while True:
                primary = provider == "genai"
                requested_model = genai_model if primary else model
                attempt = {"provider": provider, "requested_model": requested_model}
                requests.append(attempt)
                request_started = loop.time()
                try:
                    remaining = (genai_deadline if primary else deadline) - loop.time()
                    if remaining <= 0:
                        raise TimeoutError()
                    pending_request = asyncio.create_task((complete_genai if primary else complete)(
                        genai_api_key if primary else api_key,
                        requested_model,
                        messages,
                        remaining,
                        max_tokens,
                        response_schema=schema,
                        tools=tools,
                        tool_choice=tool_choice,
                    ))
                    try:
                        while not pending_request.done():
                            await asyncio.wait({pending_request}, timeout=0.5)
                            if snapshot.get("demo_state_id") and demo_state.current_id() != snapshot["demo_state_id"]:
                                raise ValueError("Demo state changed during request; await a fresh state")
                        result = await pending_request
                    finally:
                        if not pending_request.done():
                            pending_request.cancel()
                            await asyncio.gather(pending_request, return_exceptions=True)
                    attempt.update(
                        response_id=result.get("response_id"), usage=result.get("usage")
                    )
                    calls = result.get("tool_calls")
                    if calls:
                        if tool_choice == "none" or not controller:
                            raise ValueError("Tool calls are not available in this phase")
                        controller.validate_batch(calls)
                    elif not tools or tool_choice == "none":
                        parse_response(result["content"], rooms)
                    return {
                        **result,
                        "provider": provider,
                        "requested_model": requested_model,
                    }
                except Exception as exc:
                    # Failure categories are useful without retaining credentials or API bodies.
                    attempt["error"] = type(exc).__name__
                    if (not primary or (snapshot.get("demo_state_id")
                            and demo_state.current_id() != snapshot["demo_state_id"])):
                        raise
                    provider = "openrouter"
                finally:
                    attempt["elapsed_seconds"] = round(loop.time() - request_started, 3)
                    write_json(output_dir / "request_status.json", {"requests": requests})

        result = await request()
        if result.get("tool_calls"):
            calls = result["tool_calls"]
            messages.append(result["message"])
            # Sequential execution keeps the intent journal consistent. All calls
            # were validated together before the first side effect.
            for call in calls:
                if snapshot.get("demo_state_id") and demo_state.current_id() != snapshot["demo_state_id"]:
                    raise ValueError("Demo state changed during action batch")
                outcome = await controller.execute(call)
                messages.append({
                    "role": "tool", "tool_call_id": call["id"],
                    "content": json.dumps(outcome),
                })
            result = await request(tool_choice="none")
        elif tools:
            try:
                parse_response(result["content"], rooms)
            except ValueError:
                # Tool-selection replies are unconstrained. If their prose does
                # not fit the display contract, use the structured summary phase.
                messages.append({"role": "user", "content":
                    "No new tools were executed. Return the final JSON summary now, "
                    "with every room message at most 130 characters and complete sentences. "
                    "Do not describe new actions as completed."})
                result = await request(tool_choice="none")
    cycle_id = controller.inventory.get("demo_state_id") if controller else None
    if cycle_id and demo_state.current_id() != cycle_id:
        raise ValueError(
            "Demo state changed during inference; discard superseded assessment"
        )
    recommendation = parse_response(result["content"], rooms)
    generated_at = timestamp()
    record = {
        "schema_version": 7,
        "outdoor_context": snapshot.get("outdoor_context", {}),
        "demo_state_id": cycle_id,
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
