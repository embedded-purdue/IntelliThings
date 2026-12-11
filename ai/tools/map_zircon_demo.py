"""Bind existing demo HA entities to Zircon cards; default is a dry run.

Run from the repository root with .venv/bin/python ai/tools/map_zircon_demo.py
Add --apply to back up and save the plan through the Zircon proxy API.
The proxy also synchronizes the saved plan to its connected Zircon account.
"""

import argparse
import copy
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--spotlights-only", action="store_true", help="Move action anchors without rebuilding heatmap or overview bindings")
    parser.add_argument("--proxy", default="http://127.0.0.1:11200")
    args = parser.parse_args()
    load_dotenv(ROOT.parent / ".env")
    config = json.loads((ROOT / "config/zircon_demo.json").read_text())
    with httpx.Client(timeout=30) as client:
        response = client.get(
            os.environ["HA_BASE_URL"].rstrip("/") + "/api/states",
            headers={"Authorization": "Bearer " + os.environ["HA_LONG_LIVED_TOKEN"]},
        )
        response.raise_for_status()
        entities = {e["entity_id"]: e for e in response.json()}
        url = args.proxy.rstrip("/")
        query = {"group": config["group"], "project": config["project"]}

        def fetch():
            r = client.get(url + "/offline/api/pub/methods/load_designer", params=query)
            r.raise_for_status()
            return r.json()["spacePlan"]

        original = fetch()
        plan = copy.deepcopy(original)
        units = plan["plan"]["units"]
        for uid, light in config.get("additional_lights", {}).items():
            if uid in units:
                continue
            unit = copy.deepcopy(units[light["template"]])
            unit.pop("mon", None)
            unit["info"].update(id=uid, name=light["name"])
            unit["space"]["parent"] = light["parent"]
            unit["position"]["data"]["transform"]["t"] = light["position"]
            unit["placement"]["data"]["transform"]["t"] = light["position"]
            units[uid] = unit

        # Remove only the redundant demo links owned by this mapping configuration.
        for uid in config.get("unmapped_devices", []):
            mon = units[uid].get("mon", {})
            if any(key not in ("properties", "card") for key in mon):
                raise ValueError(
                    f"Additional monitoring configuration on {uid}; review before unlinking"
                )
            if any(
                not prop.split(".", 1)[-1].startswith("intellithings_demo_")
                for prop in mon.get("properties", {})
            ):
                raise ValueError(f"Non-demo mapping on {uid}; review before unlinking")
            units[uid].pop("mon", None)

        def bind(uid, properties):
            if not properties:
                raise ValueError(f"No entities for {uid}")
            for prop in properties:
                if prop not in entities:
                    raise ValueError(f"Missing HA entity: {prop}")
            mon = units[uid].setdefault("mon", {})
            mon.setdefault("properties", {}).update({p: True for p in properties})
            mon["card"] = {
                "type": "sensor-card",
                "data": {"items": [{"prp": p} for p in properties]},
            }

        # Reset the previous demo-only cards before assigning the compact presentation.
        owned = (
            set(config["rooms"])
            | set(config["devices"])
            | set(config["room_anchors"].values())
            | set(config.get("spotlight_anchors", {}).values())
            | set(config.get("retired_spotlight_anchors", []))
        )
        for uid in owned:
            mon = units[uid].get("mon", {})
            # Keep room heatmap roles but suppress duplicate room-area cards.
            if uid in config["rooms"]:
                mon["card"] = {"type": "hidden", "data": {}}
            else:
                units[uid].pop("mon", None)

        for room, uid in config["room_anchors"].items():
            prefix = f"intellithings_demo_{room}_"
            props = sorted(e for e in entities if e.split(".", 1)[1].startswith(prefix))
            props += sorted(
                e
                for e in entities
                if e.split(".", 1)[1].startswith(f"intellithings_requested_{room}_")
            )
            if room == "home":
                props = ["sensor.ai_summary_overall"] + props
                displayed = [
                    "sensor.intellithings_demo_cycle_status",
                    "sensor.ai_summary_overall",
                    "sensor.intellithings_ai_updated",
                ]
                units[uid]["info"]["name"] = "Home AI overview"
            else:
                displayed = [
                    f"sensor.intellithings_overview_{room}",
                    f"sensor.intellithings_ai_note_{room}",
                ]
                props += [f"sensor.intellithings_intent_{room}"]
                units[uid]["info"]["name"] = (
                    room.replace("_", " ").title() + " overview"
                )
            bind(uid, list(dict.fromkeys(props + displayed)))
            units[uid]["mon"]["card"]["data"]["items"] = [{"prp": p} for p in displayed]
            if room != "home":
                area_uid = next(k for k, v in config["rooms"].items() if v == room)
                # Zircon samples devices, not area roles. Use the existing overview
                # anchor (already inside the correct room), avoiding extra devices.
                roles = units[uid]["mon"].setdefault("roles", {})
                for role, key in [
                    ("rkqaX00R:data_point", "temperature_c"),
                    ("LEb6N1EY:data_point", "humidity_pct"),
                ]:
                    roles[role] = {"prp": "sensor." + prefix + key, "data": {}}
                    if area_uid != uid:
                        units[area_uid].get("mon", {}).get("roles", {}).pop(role, None)
                # Kitchen is an object within the open-plan living area. Its heat
                # sample blends with living room; enclosed areas exclude neighbours.
                area = units[area_uid]
                if area["space"]["type"] == "area":
                    area.setdefault("mon", {}).setdefault("views", {})[
                        "room-heatmap"
                    ] = {"type": "room-heatmap", "inputs": {"enabled": True}}

        for uid in config["featured_devices"]:
            mapping = config["devices"][uid]
            suffix = f"intellithings_demo_{mapping['room']}_{mapping['key']}"
            actual = [e for e in entities if e.split(".", 1)[1] == suffix]
            display = f"sensor.intellithings_display_{mapping['room']}_{mapping['key']}"
            bind(uid, actual + [display])
            units[uid]["mon"]["card"]["data"]["items"] = [{"prp": display}]

        for room, uid in config.get("spotlight_anchors", {}).items():
            display = f"sensor.intellithings_spotlight_{room}"
            bind(uid, [display])
            units[uid]["info"]["name"] = (
                room.replace("_", " ").title() + " current attention"
            )

        if args.spotlights_only:
            proposed = units
            plan = copy.deepcopy(original)
            units = plan["plan"]["units"]
            # Retire only the old spotlight properties/cards. Preserve heatmap
            # roles, geometry, and unrelated entity bindings on every object.
            for uid in config.get("retired_spotlight_anchors", []):
                mon = units[uid].get("mon", {})
                props = mon.get("properties", {})
                for prop in list(props):
                    if prop.startswith("sensor.intellithings_spotlight_"):
                        del props[prop]
                card = mon.get("card", {})
                items = card.get("data", {}).get("items", [])
                if any(item.get("prp", "").startswith("sensor.intellithings_spotlight_") for item in items):
                    kept = [item for item in items if not item.get("prp", "").startswith("sensor.intellithings_spotlight_")]
                    mon["card"] = {"type": "sensor-card", "data": {"items": kept}} if kept else {"type": "hidden", "data": {}}
            for room, uid in config["spotlight_anchors"].items():
                if uid not in units:
                    units[uid] = copy.deepcopy(proposed[uid])
                mon = units[uid].setdefault("mon", {})
                entity = f"sensor.intellithings_spotlight_{room}"
                mon.setdefault("properties", {})[entity] = True
                mon["card"] = {"type": "sensor-card", "data": {"items": [{"prp": entity}]}}
                units[uid]["info"]["name"] = room.replace("_", " ").title() + (" action light" if room != "home" else " activity")

        changed = [uid for uid in units if units[uid] != original["plan"]["units"].get(uid)]
        print(
            f'{len(config["room_anchors"])} overview cards, '
            f'{len(config.get("spotlight_anchors", {}))} conditional indicators; {len(changed)} changed objects'
        )
        if not args.apply or not changed:
            return
        if fetch() != original:
            raise RuntimeError(
                "Floorplan changed during preparation; retry to preserve edits"
            )
        backup_dir = Path.home() / ".local/state/intellithings/zircon"
        backup_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        backup = backup_dir / f"floorplan-before-{stamp}.json"
        backup.write_text(json.dumps(original, indent=2) + "\n")
        backup.chmod(0o600)
        print(f"Backup: {backup}")
        endpoint = (
            f'/offline/api/pub/groups/{config["group"]}/projects/'
            f'{config["project"]}/space_plans/{plan["info"]["id"]}'
        )
        response = client.put(url + endpoint, json=plan)
        response.raise_for_status()
        saved = fetch()
        for uid in changed:
            if saved["plan"]["units"][uid] != units[uid]:
                raise RuntimeError(f"Saved object differs: {uid}; backup retained")
        print("Saved and read-back verified. Reload the Zircon viewer.")


if __name__ == "__main__":
    main()
