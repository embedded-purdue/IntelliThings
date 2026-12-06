#!/usr/bin/env python3
"""Publish a random demo snapshot. Install the dependency: pip install paho-mqtt."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import random
import socket
import sys
import tomllib


DEFAULT_TOPIC = "intellithings/demo/living_room"
DEFAULT_CONFIG = Path(__file__).resolve().parent / ".cargo" / "esp-config.toml"


def load_auth(path):
    """Read Cargo environment entries, supporting strings and { value = ... }."""
    try:
        with path.open("rb") as config_file:
            config = tomllib.load(config_file)
    except tomllib.TOMLDecodeError:
        raise ValueError(f"Cannot parse MQTT configuration in {path}") from None

    env = config.get("env", {})
    if not isinstance(env, dict):
        raise ValueError(f"Expected an [env] table in {path}")
    credentials = {}
    for key, auth_key in (("MQTT_USER", "username"), ("MQTT_PASSWORD", "password")):
        value = env.get(key)
        if isinstance(value, dict):
            value = value.get("value")
        if not isinstance(value, str) or not value:
            raise ValueError(f"Set a non-empty {key} in {path}'s [env] table")
        credentials[auth_key] = value
    return credentials


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="192.168.1.2")
    parser.add_argument("--port", type=int, default=1883)
    parser.add_argument("--topic", default=DEFAULT_TOPIC)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG,
                        help="Cargo config containing MQTT_USER and MQTT_PASSWORD")
    parser.add_argument("--json", type=Path, help="Read a snapshot from a JSON file")
    parser.add_argument("--text", help="Override the display summary")
    parser.add_argument("--retain", action="store_true", help="Keep the snapshot on the broker")
    parser.add_argument("--dry-run", action="store_true", help="Print JSON without connecting")
    args = parser.parse_args()

    try:
        if args.json:
            payload = json.loads(args.json.read_text(encoding="utf-8"))
        else:
            pm1 = random.randint(0, 25)
            pm2_5 = pm1 + random.randint(0, 20)
            pm10 = pm2_5 + random.randint(0, 30)
            payload = {
                "light_on": random.choice((False, True)),
                "fan_on": random.choice((False, True)),
                "washer_on": random.choice((False, True)),
                "dryer_on": random.choice((False, True)),
                "temperature_c": round(random.uniform(18.0, 30.0), 1),
                "humidity_pct": round(random.uniform(30.0, 70.0), 1),
                "voc_index": random.randint(1, 250),
                "co2_ppm": random.randint(400, 1800),
                "lux": round(random.uniform(10.0, 1000.0), 1),
                "distance_mm": random.randint(100, 2000),
                "pm1_0_ugm3": pm1,
                "pm2_5_ugm3": pm2_5,
                "pm10_ugm3": pm10,
                "presence": random.choice((False, True)),
            }
        if not isinstance(payload, dict):
            parser.error("The JSON payload must be an object")
        if args.text is not None:
            payload["text"] = args.text
        text = payload.get("text")
        if text is not None and not isinstance(text, str):
            parser.error("text must be a string or null")
        if isinstance(text, str) and len(text.encode("utf-8")) > 512:
            parser.error("Keep text within the display's 512-byte UTF-8 capacity")
        payload.setdefault("ts", datetime.now(timezone.utc).isoformat(timespec="seconds"))
        encoded = json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        # Leave room for the topic and MQTT headers within the firmware's 2048-byte limit.
        if len(encoded.encode("utf-8")) + len(args.topic.encode("utf-8")) + 64 > 2048:
            parser.error("Payload is too large for the firmware's MQTT packet limit")
        auth = load_auth(args.config)
        if args.dry_run:
            print(encoded)
            return 0

        try:
            from paho.mqtt import client as mqtt, publish
        except ImportError:
            parser.error("Install the dependency first: python3 -m pip install paho-mqtt")

        socket.setdefaulttimeout(10)
        publish.single(
            args.topic,
            payload=encoded,
            qos=1,
            retain=args.retain,
            hostname=args.host,
            port=args.port,
            auth=auth,
            protocol=mqtt.MQTTv5,
        )
        print(f"Published to {args.host}:{args.port}/{args.topic}")
        print(encoded)
        return 0
    except (OSError, ValueError, TypeError) as error:
        print(f"Publish failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
