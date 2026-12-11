"""Associate demo assessments and requested changes with one observed demo snapshot."""

import os
from pathlib import Path
import json
from datetime import datetime, timezone
from agent.storage import write_json


def state_dir():
    return (
        Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state")
        / "intellithings/mcp"
    )


def read(name):
    try:
        return json.loads((state_dir() / name).read_text())
    except (FileNotFoundError, ValueError):
        return {}


def current_id():
    if os.getenv("DEMO_STATE_WATCH_ENABLED") == "1":
        try:
            seen = datetime.fromisoformat(read("demo_watch_health.json")["seen_at"])
            if (datetime.now(timezone.utc) - seen).total_seconds() > 10:
                return None
        except (KeyError, ValueError, TypeError):
            return None
    return read("demo_cycle.json").get("state_id")


def record_intent(data):
    previous = read("demo_intent.json")
    requests = (
        intent_requests(previous)
        if previous.get("state_id") == data["state_id"]
        else []
    )
    requests = [
        request for request in requests if request["entity_id"] != data["entity_id"]
    ]
    requests.append(data)
    history = read("action_history.json").get("entries", [])
    identity = (data.get("state_id"), data.get("entity_id"), data.get("ts"))
    if not any((item.get("state_id"), item.get("entity_id"), item.get("ts")) == identity for item in history):
        history.append(data)
    write_json(state_dir() / "action_history.json", {"entries": history[-200:]})
    write_json(
        state_dir() / "demo_intent.json",
        {"state_id": data["state_id"], "requests": requests},
    )


def intent_requests(record):
    return record.get("requests", [record] if record.get("room") else [])


def noteworthy(room, values):
    """Observable device conditions only; no inferred hazard or comfort thresholds."""
    notes = []
    if values.get("smoke_detected") is True:
        notes.append("Smoke alarm active")
    if isinstance(values.get("co_ppm"), (int, float)) and values["co_ppm"] > 30:
        notes.append(f"CO warning: {values['co_ppm']} ppm")
    if values.get("water_leak") is True:
        notes.append("Water leak detected")
    if values.get("security_alarm") == "triggered":
        notes.append("Security alarm triggered")
    if values.get("power_outage") is True:
        notes.append("Power outage reported")
    if room == "garage" and values.get("door_open") is True:
        notes.append("Garage door open")
    if room == "home" and values.get("front_door_locked") is False:
        notes.append("Front door unlocked")
    if room == "kitchen":
        for key, label in [("oven_on", "Oven"), ("microwave_on", "Microwave")]:
            if values.get(key) is True:
                notes.append(label + " running")
    if values.get("ac_mode") == "cool" and values.get("window_open") is True:
        notes.append("Window open while AC cools")
    return notes


def spotlight(room, values, state_id, intent):
    requests = [
        request for request in intent_requests(intent) if request.get("room") == room
    ]
    notes = noteworthy(room, values)
    critical = (values.get("smoke_detected") is True or values.get("water_leak") is True
                or values.get("security_alarm") == "triggered" or values.get("power_outage") is True
                or isinstance(values.get("co_ppm"), (int, float)) and values["co_ppm"] > 30)
    if critical and notes:
        text = "Attention · " + room.replace("_", " ").title() + ": " + "; ".join(notes)
        return text if len(text) <= 250 else text[:249] + "…"
    if state_id and intent.get("state_id") == state_id and requests:
        text = "AI actions · " + "; ".join(
            request["text"].removeprefix("AI actions · ").removeprefix("AI requests · ") for request in requests
        )
        return text if len(text) <= 250 else text[:249] + "…"
    notes = noteworthy(room, values)
    return (
        "Attention · " + room.replace("_", " ").title() + ": " + "; ".join(notes)
        if notes
        else "No active alert"
    )


def spotlight_payload(room, values, state_id, intent):
    """Keep complete action reasons in attributes, outside HA's 255-char state."""
    text = spotlight(room, values, state_id, intent)
    actions = [request for request in intent_requests(intent) if request.get("room") == room] if (
        state_id and intent.get("state_id") == state_id and text.startswith("AI actions · ")
    ) else []
    return {"text": text, "state_id": state_id, "actions": actions}
