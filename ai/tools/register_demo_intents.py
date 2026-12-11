"""Register read-only room display sensors and separate requested-state controls in HA.

Default previews entity count. --publish publishes retained MQTT discovery and
exposes only the requested-state controls to Assist. Does not command the demo master.
"""

import argparse
import json
import os
from pathlib import Path
import subprocess

import httpx
from dotenv import load_dotenv

AI = Path(__file__).resolve().parents[1]


def definitions():
    inventory = json.loads(
        (AI.parent / "demo/demo-master/demo/demo_home.json").read_text()
    )
    controls, discovery = [], []
    for area in inventory["areas"]:
        room, label = area["key"], area["label"]
        device = {
            "identifiers": ["intellithings_demo_requests_" + room],
            "name": label + " requested changes (intent only)",
            "manufacturer": "IntelliThings",
        }
        for entity in area["entities"]:
            if entity.get("internal") or entity.get("kind", "device") != "device":
                continue
            key = entity["field"]
            # Occupancy, motion and car location are observations, not device settings.
            if key in ("anyone_home", "doorbell_motion", "car"):
                continue
            domain = {"bool": "switch", "enum": "select", "number": "number"}[
                entity["type"]
            ]
            uid = f"intellithings_requested_{room}_{key}"
            topic = f"intellithings/demo/requests/{room}/{key}"
            config = {
                "name": "Requested " + label + " " + entity["label"],
                "unique_id": uid,
                "default_entity_id": domain + "." + uid,
                "device": device,
                "state_topic": topic,
                "command_topic": topic,
                "qos": 1,
                "retain": True,
                "icon": "mdi:clipboard-edit-outline",
            }
            control = {
                "entity_id": domain + "." + uid,
                "domain": domain,
                "room": room,
                "key": key,
                "label": label + " " + entity["label"],
                "description": "Intent only; does not change the simulated or physical device.",
            }
            if domain == "switch":
                config.update(payload_on="on", payload_off="off")
            elif domain == "select":
                config["options"] = control["options"] = entity["options"]
            else:
                low, high = entity["caps"]
                config.update(
                    min=low,
                    max=high,
                    step=0.1 if entity.get("dec") else 1,
                    mode="box",
                    unit_of_measurement=entity.get("unit", ""),
                )
                control.update(min=low, max=high, unit=entity.get("unit", ""))
            controls.append(control)
            discovery.append((f"homeassistant/{domain}/{uid}/config", config))
        if room != "home":
            uid = f"intellithings_overview_{room}"
            template = (
                label + " · {{ value_json.temperature_c | round(1) }} °C · "
                "{{ value_json.humidity_pct | round(0) }}% · "
                "{{ 'Occupied' if value_json.presence else 'Empty' }}"
            )
            discovery.append(
                (
                    f"homeassistant/sensor/{uid}/config",
                    {
                        "name": label + " overview",
                        "unique_id": uid,
                        "default_entity_id": "sensor." + uid,
                        "state_topic": "intellithings/demo/" + room,
                        "value_template": template,
                        "icon": "mdi:home-outline",
                        "availability_topic": "intellithings/demo/status",
                        "payload_available": "online",
                        "payload_not_available": "offline",
                    },
                )
            )
            summary_room = "bedroom" if room == "master_bedroom" else room
            note = f"intellithings_ai_note_{room}"
            discovery.append(
                (
                    f"homeassistant/sensor/{note}/config",
                    {
                        "name": label + " AI assessment display",
                        "unique_id": note,
                        "default_entity_id": "sensor." + note,
                        "state_topic": f"intellithings/ai/rooms/{summary_room}/summary",
                        "value_template": "AI {{ as_datetime(value_json.ts).strftime('%H:%M UTC') }}: {{ value_json.text }}",
                    },
                )
            )
        uid = f"intellithings_intent_{room}"
        discovery.append(
            (
                f"homeassistant/sensor/{uid}/config",
                {
                    "name": label + " latest AI action",
                    "unique_id": uid,
                    "default_entity_id": "sensor." + uid,
                    "state_topic": f"intellithings/ai/intents/{room}",
                    "value_template": "{{ value_json.text }}",
                    "icon": "mdi:clipboard-edit-outline",
                },
            )
        )
    discovery.append(("homeassistant/sensor/intellithings_action_history/config", {
        "name": "Agent action history", "unique_id": "intellithings_action_history",
        "default_entity_id": "sensor.intellithings_action_history",
        "state_topic": "intellithings/ai/action_history", "value_template": "{{ value_json.text }}",
        "json_attributes_topic": "intellithings/ai/action_history",
        "json_attributes_template": "{{ {'entries': value_json.entries} | tojson }}",
        "icon": "mdi:history",
    }))
    mapping = json.loads((AI / "config/zircon_demo.json").read_text())
    for room in mapping.get("spotlight_anchors", {}):
        uid = f"intellithings_spotlight_{room}"
        discovery.append(
            (
                f"homeassistant/sensor/{uid}/config",
                {
                    "name": room.replace("_", " ").title() + " current attention",
                    "unique_id": uid,
                    "default_entity_id": "sensor." + uid,
                    "state_topic": f"intellithings/ai/spotlights/{room}",
                    "json_attributes_topic": f"intellithings/ai/spotlights/{room}",
                    "json_attributes_template": "{{ {'actions': value_json.actions | default([]), 'state_id': value_json.state_id | default('')} | tojson }}",
                    "value_template": "{{ value_json.text }}",
                },
            )
        )
    discovery.append(
        (
            "homeassistant/sensor/intellithings_demo_cycle_status/config",
            {
                "name": "Demo assessment status",
                "unique_id": "intellithings_demo_cycle_status",
                "default_entity_id": "sensor.intellithings_demo_cycle_status",
                "state_topic": "intellithings/ai/demo_cycle_status",
                "value_template": "{{ value_json.text }}",
            },
        )
    )
    discovery.append(
        (
            "homeassistant/sensor/intellithings_ai_status/config",
            {
                "name": "Home AI status display",
                "unique_id": "intellithings_ai_status",
                "default_entity_id": "sensor.intellithings_ai_status",
                "state_topic": "intellithings/ai/inference_status",
                "value_template": "{{ 'AI thinking…' if value_json.state == 'start thinking' else 'Home AI · latest assessment' }}",
            },
        )
    )
    discovery.append(
        (
            "homeassistant/sensor/intellithings_ai_updated/config",
            {
                "name": "AI summary updated",
                "unique_id": "intellithings_ai_updated",
                "default_entity_id": "sensor.intellithings_ai_updated",
                "state_topic": "intellithings/ai/summary",
                "value_template": "{{ value_json.display_time_et | default('') }}",
            },
        )
    )
    for uid in mapping.get("featured_devices", []):
        target = mapping["devices"][uid]
        room, key = target["room"], target["key"]
        area = next(a for a in inventory["areas"] if a["key"] == room)
        field = next(e for e in area["entities"] if e["field"] == key)
        label = (
            field["label"]
            if field["label"].lower().startswith(area["label"].lower())
            else area["label"] + " " + field["label"]
        )
        value = "value_json." + key
        if field["type"] == "bool":
            false_label, true_label = field.get("labels", ["off", "on"])
            value = f"'{true_label}' if {value} else '{false_label}'"
        unique = f"intellithings_display_{room}_{key}"
        discovery.append(
            (
                f"homeassistant/sensor/{unique}/config",
                {
                    "name": label + " display",
                    "unique_id": unique,
                    "default_entity_id": "sensor." + unique,
                    "state_topic": "intellithings/demo/" + room,
                    "value_template": label + ": {{ " + value + " }}",
                    "availability_topic": "intellithings/demo/status",
                    "payload_available": "online",
                    "payload_not_available": "offline",
                },
            )
        )
    return controls, discovery


def expose(token, base, ids):
    # Use HA's installed WebSocket client; no additional host dependency or stored token.
    code = """
import asyncio,json,sys,aiohttp
async def main():
 d=json.load(sys.stdin)
 async with aiohttp.ClientSession() as s:
  async with s.ws_connect(d['base'].replace('http','ws',1)+'/api/websocket') as w:
   await w.receive_json();await w.send_json({'type':'auth','access_token':d['token']})
   assert (await w.receive_json())['type']=='auth_ok'
   for i,entity in enumerate(d['ids'],1):
    await w.send_json({'id':i,'type':'homeassistant/expose_entity','entity_ids':[entity],'assistants':['conversation'],'should_expose':True})
    r=await w.receive_json()
    if not r.get('success'):raise RuntimeError(str(r.get('error')))
 print('Requested-state controls exposed to Assist')
asyncio.run(main())
"""
    subprocess.run(
        ["docker", "exec", "-i", "homeassistant", "python", "-c", code],
        input=json.dumps({"base": base, "token": token, "ids": ids}),
        text=True,
        check=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    controls, discovery = definitions()
    print(f"{len(controls)} intent-only controls; {len(discovery)} discovery records")
    if not args.publish:
        return
    load_dotenv(AI.parent / ".env")
    base, token = (
        os.environ["HA_BASE_URL"].rstrip("/"),
        os.environ["HA_LONG_LIVED_TOKEN"],
    )
    with httpx.Client(
        base_url=base, headers={"Authorization": "Bearer " + token}, timeout=15
    ) as ha:
        existing = ha.get("/api/states")
        existing.raise_for_status()
        existing = {e["entity_id"] for e in existing.json()}
        for topic, config in discovery:
            r = ha.post(
                "/api/services/mqtt/publish",
                json={
                    "topic": topic,
                    "payload": json.dumps(config),
                    "qos": 1,
                    "retain": True,
                },
            )
            r.raise_for_status()
            # Initial display message only, never initialize a requested device setting.
            if (
                topic.startswith("homeassistant/sensor/intellithings_intent_")
                and config["default_entity_id"] not in existing
            ):
                r = ha.post(
                    "/api/services/mqtt/publish",
                    json={
                        "topic": config["state_topic"],
                        "payload": json.dumps({"text": "No AI action recorded"}),
                        "qos": 1,
                        "retain": True,
                    },
                )
                r.raise_for_status()
    expose(token, base, [c["entity_id"] for c in controls])
    (AI / "config/demo_intents.json").write_text(
        json.dumps({"controls": controls}, indent=2) + "\n"
    )
    print("Registered. Set DEMO_INTENTS_ENABLED=1 to enable intent-only AI tools.")


if __name__ == "__main__":
    main()
