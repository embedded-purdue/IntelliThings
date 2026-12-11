#!/usr/bin/env python3
"""Watch demo-master snapshots, refresh conditional indicators, and trigger the AI.

Subscribes to MQTT home_updated events for inference triggers.
Reads the demo master HTTP API for current-state indicators and publishes through HA.
Does not change the demo master's settings or values.
"""

import asyncio
import hashlib
import json
import os
from pathlib import Path
import sys

import httpx
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent import demo_state, demo_events
from agent.storage import write_json, timestamp

ROOMS = [
    "home",
    "master_bedroom",
    "second_bedroom",
    "kitchen",
    "living_room",
    "bathroom",
    "garage",
    "office",
    "laundry",
]


def decode(meta, state):
    entities = meta["entities"]
    values = state["v"]
    if len(entities) != len(values):
        raise ValueError("Demo metadata/value count mismatch")
    rooms = {room: {} for room in [*ROOMS, "outside"]}
    for entity, value in zip(entities, values):
        key = entity["key"]
        room, field = key.split(".", 1)
        if room not in rooms:
            continue
        if entity["type"] == "bool":
            value = bool(value)
        elif entity["type"] == "enum":
            value = entity["options"][int(value)]
        rooms[room][field] = value
    return rooms


async def refresh_metadata(device, board, meta, state):
    """Reload a demo schema changed by firmware without restarting the watcher."""
    if len(meta["entities"]) == len(state["v"]):
        return meta
    response = await device.get(board + "/api/meta")
    response.raise_for_status()
    return response.json()


async def service_active():
    proc = await asyncio.create_subprocess_exec(
        "systemctl",
        "--user",
        "is-active",
        "intellithings-context.service",
        stdout=asyncio.subprocess.PIPE,
    )
    out, _ = await proc.communicate()
    return out.decode().strip() in ("active", "activating", "deactivating")


async def run():
    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
    board = os.getenv("DEMO_MASTER_URL", "http://192.168.1.3").rstrip("/")
    headers = {"Authorization": "Bearer " + os.environ["HA_LONG_LIVED_TOKEN"]}
    cache = {}
    previous = None
    pending = None
    events = demo_events.EventQueue(demo_state.state_dir() / "demo_events.json")
    listener = asyncio.create_task(demo_events.listen(events))
    failures = 0
    async with httpx.AsyncClient(timeout=5) as device, httpx.AsyncClient(
        base_url=os.environ["HA_BASE_URL"].rstrip("/"), headers=headers, timeout=8
    ) as ha:

        async def publish(topic, payload):
            encoded = json.dumps(payload, sort_keys=True)
            if cache.get(topic) == encoded:
                return
            response = await ha.post(
                "/api/services/mqtt/publish",
                json={"topic": topic, "payload": encoded, "qos": 1, "retain": True},
            )
            response.raise_for_status()
            cache[topic] = encoded

        meta_response = await device.get(board + "/api/meta")
        meta_response.raise_for_status()
        meta = meta_response.json()
        while True:
            try:
                response = await device.get(board + "/api/state")
                response.raise_for_status()
                state = response.json()
                if not state.get("publish") or not state.get("mqtt"):
                    raise ValueError("Demo publishing is unavailable")
                if state.get("state") == "rolling":
                    write_json(
                        demo_state.state_dir() / "demo_cycle.json", {"state_id": None}
                    )
                    previous = None
                    for room in ROOMS:
                        await publish(
                            f"intellithings/ai/spotlights/{room}",
                            {"text": "No active alert", "actions": []},
                        )
                    await publish(
                        "intellithings/ai/demo_cycle_status",
                        {"text": "Demo rolling · awaiting new state"},
                    )
                    await asyncio.sleep(1)
                    continue
                refreshed = await refresh_metadata(device, board, meta, state)
                if refreshed is not meta:
                    meta = refreshed
                    # Take a fresh state with the refreshed schema.
                    continue
                rooms = decode(meta, state)
                failures = 0
                write_json(demo_state.state_dir() / "demo_watch_health.json", {"seen_at": timestamp()})
                identity = hashlib.sha256(
                    json.dumps(
                        {"seq": state["seq"], "v": state["v"]}, sort_keys=True
                    ).encode()
                ).hexdigest()[:20]
                if identity != previous:
                    write_json(
                        demo_state.state_dir() / "demo_cycle.json",
                        {
                            "state_id": identity,
                            "seq": state["seq"],
                            "observed_at": timestamp(),
                            "scenario": state.get("scenario"),
                            "rooms": rooms,
                            "outdoor_context": {
                                "source": "demo_master", "simulated": True,
                                "observations": {e["key"].split(".", 1)[1]: {
                                    "value": rooms["outside"][e["key"].split(".", 1)[1]],
                                    "unit": e.get("unit", "")}
                                    for e in meta["entities"] if e["key"].startswith("outside.")},
                            },
                        },
                    )
                    previous = identity
                    print(f"New demo state {identity}; observations refreshed", flush=True)
                    for room in ROOMS:
                        await publish(
                            f"intellithings/ai/intents/{room}",
                            {"text": "No AI action recorded", "state_id": identity},
                        )
                intent = demo_state.read("demo_intent.json")
                for room in ROOMS:
                    await publish(
                        f"intellithings/ai/spotlights/{room}",
                        demo_state.spotlight_payload(room, rooms[room], identity, intent),
                    )
                pending = events.data["pending"]
                ready = events.ready()
                active = await service_active()
                if ready and not active:
                    proc = await asyncio.create_subprocess_exec(
                        "systemctl",
                        "--user",
                        "start",
                        "--no-block",
                        "intellithings-context.service",
                    )
                    if await proc.wait() == 0:
                        events.acknowledge(ready["event"]["event_id"])
                        pending = events.data["pending"]
                        active = True
                record = demo_state.read("inference.json")
                if pending:
                    status = "New demo state · awaiting AI"
                elif active:
                    status = "AI assessing current demo state…"
                elif record.get("demo_state_id") == identity:
                    status = (
                        "AI assessed · actions shown"
                        if intent.get("state_id") == identity
                        else "AI assessed · no changes needed"
                    )
                else:
                    status = "Assessment unavailable · awaiting next run"
                await publish(
                    "intellithings/ai/demo_cycle_status",
                    {"text": status, "state_id": identity},
                )
            except Exception as exc:
                failures += 1
                print(f"Demo watcher: {type(exc).__name__}", flush=True)
                if failures >= 3:
                    # Invalidate active intent when the source is unavailable.
                    write_json(
                        demo_state.state_dir() / "demo_cycle.json", {"state_id": None}
                    )
                    previous = None
                    try:
                        await publish(
                            "intellithings/ai/demo_cycle_status",
                            {"text": "Demo offline · last assessment shown"},
                        )
                        for room in ROOMS:
                            await publish(
                                f"intellithings/ai/spotlights/{room}",
                                {"text": "No active alert", "actions": []},
                            )
                    except Exception:
                        pass
            await asyncio.sleep(1)


if __name__ == "__main__":
    asyncio.run(run())
