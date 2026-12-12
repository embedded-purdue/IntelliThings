"""Typed, allowlisted HA requests for the demo; never modify observed device states."""

import asyncio
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import httpx
from agent import demo_state

CONFIG = Path(__file__).resolve().parents[1] / "config/demo_intents.json"
TOOL = "request_demo_device_change"


async def discover():
    if not CONFIG.exists():
        return [], []
    controls = json.loads(CONFIG.read_text())["controls"]
    async with client() as ha:
        response = await ha.get("/api/states")
        response.raise_for_status()
        states = {e["entity_id"]: e for e in response.json()}
    available = [
        {**c, "requested_state": states[c["entity_id"]]["state"]}
        for c in controls
        if c["entity_id"] in states and states[c["entity_id"]]["state"] != "unavailable"
    ]
    cycle_id = (
        demo_state.current_id()
        if os.getenv("DEMO_STATE_WATCH_ENABLED") == "1"
        else None
    )
    previous = demo_state.read("demo_intent.json")
    observed = demo_state.read("demo_cycle.json")
    for control in available:
        control["demo_state_id"] = cycle_id
        control["observed_state"] = (observed.get("rooms", {}).get(control["room"], {}).get(control["key"])
                                     if cycle_id and observed.get("state_id") == cycle_id else None)
        control["requested_for_current_state"] = bool(
            cycle_id
            and previous.get("state_id") == cycle_id
            and any(
                request.get("entity_id") == control["entity_id"]
                for request in demo_state.intent_requests(previous)
            )
        )
    if not available:
        return [], []
    return available, [
        {
            "type": "function",
            "function": {
                "name": TOOL,
                "description": "Record a requested demo device state in Home Assistant. This records intent only: the demo master and observed sensor values do not change.",
                "parameters": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["entity_id", "value", "reason"],
                    "properties": {
                        "entity_id": {
                            "type": "string",
                            "enum": [c["entity_id"] for c in available],
                        },
                        "reason": {
                            "type": "string", "minLength": 1, "maxLength": 130,
                            "description": "Brief user-facing explanation: the observed condition and purpose of this action. At most 130 characters; no invented cause, trend or outcome.",
                        },
                        "value": {
                            "type": "string",
                            "description": "on/off for switches, exact option for selects, or a decimal number within the configured limits.",
                        },
                    },
                },
            },
        }
    ]


def client():
    return httpx.AsyncClient(
        base_url=os.environ["HA_BASE_URL"].rstrip("/"),
        headers={"Authorization": "Bearer " + os.environ["HA_LONG_LIVED_TOKEN"]},
        timeout=8,
    )


def service_call(args, controls):
    if not isinstance(args, dict) or set(args) != {"entity_id", "value", "reason"}:
        raise ValueError("Exact entity_id, value and reason are required")
    reason = args["reason"]
    if not isinstance(reason, str) or not reason.strip() or len(reason) > 130 or any(ord(c) < 32 for c in reason):
        raise ValueError("Reason must be a nonblank single line of at most 130 characters")
    control = next((c for c in controls if c["entity_id"] == args["entity_id"]), None)
    if not control or not isinstance(args["value"], str):
        raise ValueError("Unknown requested-state target or invalid value")
    value = args["value"]
    data = {"entity_id": control["entity_id"]}
    if control["domain"] == "switch":
        if value not in ("on", "off"):
            raise ValueError("Switch value must be on or off")
        service = "turn_" + value
    elif control["domain"] == "select":
        if value not in control["options"]:
            raise ValueError("Value is not a configured option")
        service = "select_option"
        data["option"] = value
    else:
        number = float(value)
        if not control["min"] <= number <= control["max"]:
            raise ValueError("Requested value is outside configured limits")
        service = "set_value"
        data["value"] = number
    return control, service, data


def display_value(control, value):
    if control["domain"] == "switch" and value in (True, False, "on", "off"):
        enabled = value is True or value == "on"
        if control["key"] == "front_door_locked":
            return "locked" if enabled else "unlocked"
        if control["key"] in ("window_open", "door_open"):
            return "open" if enabled else "closed"
        return "on" if enabled else "off"
    return str(value) if value is not None else "unknown"


def same_value(control, observed, target):
    """Compare actual observations, not the persisted requested-state helper."""
    if observed is None:
        return False
    if control["domain"] == "switch":
        if isinstance(observed, bool):
            observed = "on" if observed else "off"
        return observed == target
    if control["domain"] == "number":
        try:
            return abs(float(observed) - float(target)) < 0.001
        except (TypeError, ValueError):
            return False
    return observed == target


async def execute(args, controls):
    control, service, data = service_call(args, controls)
    expected = control.get("demo_state_id")
    if expected and demo_state.current_id() != expected:
        raise ValueError("Demo state changed; this request is stale")
    snapshot = demo_state.read("demo_cycle.json")
    observed = snapshot.get("rooms", {}).get(control.get("room"), {}).get(control.get("key"))
    if same_value(control, observed, args["value"]):
        return {"status": "skipped_no_change", "entity_id": control["entity_id"],
                "observed_value": observed, "actual_device_changed": False,
                "message": "The observed state already matches this target; no action taken."}
    previous = demo_state.read("demo_intent.json")
    if expected and previous.get("state_id") == expected:
        recorded = next((r for r in demo_state.intent_requests(previous)
                         if r.get("entity_id") == control["entity_id"]), None)
        if recorded:
            return {"status": "skipped_duplicate", "entity_id": control["entity_id"],
                    "existing_target": recorded.get("requested_value"), "actual_device_changed": False,
                    "message": "This control already has an action for this snapshot; no new action taken."}
    async with client() as ha:
        response = await ha.post(
            f'/api/services/{control["domain"]}/{service}', json=data
        )
        response.raise_for_status()
        for _ in range(10):
            response = await ha.get("/api/states/" + control["entity_id"])
            response.raise_for_status()
            state = response.json()["state"]
            equal = state == args["value"]
            if control["domain"] == "number":
                try:
                    equal = abs(float(state) - float(args["value"])) < 0.001
                except ValueError:
                    equal = False
            if equal:
                if expected and demo_state.current_id() != expected:
                    return {
                        "status": "superseded",
                        "actual_device_changed": False,
                        "message": "Intent helper recorded, but a newer demo state replaced this assessment.",
                    }
                now = datetime.now(timezone.utc)
                text = (
                    f"AI actions · {control['label']}: {display_value(control, observed)} → "
                    f"{display_value(control, args['value'])}{control.get('unit', '')}"
                )
                demo_state.record_intent(
                    {
                        "state_id": expected,
                        "room": control["room"],
                        "entity_id": control["entity_id"],
                        "requested_value": state,
                        "reason": args["reason"].strip(),
                        "text": text,
                        "ts": now.isoformat(),
                    }
                )
                history = demo_state.read("action_history.json")
                history["text"] = now.isoformat()
                result = await ha.post("/api/services/mqtt/publish", json={
                    "topic": "intellithings/ai/action_history", "payload": json.dumps(history),
                    "qos": 1, "retain": True,
                })
                result.raise_for_status()
                # A room can receive several requests in this cycle. Publish the
                # combined text so HA does not show only the last action.
                requests = demo_state.intent_requests(demo_state.read("demo_intent.json"))
                room_text = "AI actions · " + "; ".join(
                    r["text"].removeprefix("AI actions · ").removeprefix("AI requests · ")
                    for r in requests if r.get("room") == control["room"]
                )
                room_text = room_text if len(room_text) <= 250 else room_text[:249] + "…"
                result = await ha.post(
                    "/api/services/mqtt/publish",
                    json={
                        "topic": f"intellithings/ai/intents/{control['room']}",
                        "payload": json.dumps(
                            {"text": room_text, "ts": now.isoformat(), "state_id": expected}
                        ),
                        "qos": 1,
                        "retain": True,
                    },
                )
                result.raise_for_status()
                return {
                    "status": "intent_recorded",
                    "reason": args["reason"].strip(),
                    "entity_id": control["entity_id"],
                    "requested_value": state,
                    "actual_device_changed": False,
                }
            await asyncio.sleep(0.2)
    raise TimeoutError(
        "Home Assistant did not confirm the requested-state helper; do not claim the physical device changed"
    )
