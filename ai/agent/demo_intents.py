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
    for control in available:
        control["demo_state_id"] = cycle_id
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
                    "required": ["entity_id", "value"],
                    "properties": {
                        "entity_id": {
                            "type": "string",
                            "enum": [c["entity_id"] for c in available],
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
    if not isinstance(args, dict) or set(args) != {"entity_id", "value"}:
        raise ValueError("Exact entity_id and value are required")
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


async def execute(args, controls):
    control, service, data = service_call(args, controls)
    expected = control.get("demo_state_id")
    if expected and demo_state.current_id() != expected:
        raise ValueError("Demo state changed; this request is stale")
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
                observed = (
                    demo_state.read("demo_cycle.json")
                    .get("rooms", {})
                    .get(control["room"], {})
                    .get(control["key"])
                )
                text = (
                    f"AI requests · {control['label']}: {display_value(control, observed)} → "
                    f"{display_value(control, args['value'])}{control.get('unit', '')}"
                )
                demo_state.record_intent(
                    {
                        "state_id": expected,
                        "room": control["room"],
                        "entity_id": control["entity_id"],
                        "requested_value": state,
                        "text": text,
                        "ts": now.isoformat(),
                    }
                )
                result = await ha.post(
                    "/api/services/mqtt/publish",
                    json={
                        "topic": f"intellithings/ai/intents/{control['room']}",
                        "payload": json.dumps(
                            {"text": text, "ts": now.isoformat(), "state_id": expected}
                        ),
                        "qos": 1,
                        "retain": True,
                    },
                )
                result.raise_for_status()
                return {
                    "status": "intent_recorded",
                    "entity_id": control["entity_id"],
                    "requested_value": state,
                    "actual_device_changed": False,
                }
            await asyncio.sleep(0.2)
    raise TimeoutError(
        "Home Assistant did not confirm the requested-state helper; do not claim the physical device changed"
    )
