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
    write_json(
        state_dir() / "demo_intent.json",
        {"state_id": data["state_id"], "requests": requests},
    )


def intent_requests(record):
    return record.get("requests", [record] if record.get("room") else [])


def noteworthy(room, values):
    """Observable device conditions only; no inferred hazard or comfort thresholds."""
    notes = []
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
    if state_id and intent.get("state_id") == state_id and requests:
        text = "AI requests · " + "; ".join(
            request["text"].removeprefix("AI requests · ") for request in requests
        )
        return text if len(text) <= 250 else text[:249] + "…"
    notes = noteworthy(room, values)
    return (
        "Attention · " + room.replace("_", " ").title() + ": " + "; ".join(notes)
        if notes
        else "No active alert"
    )
