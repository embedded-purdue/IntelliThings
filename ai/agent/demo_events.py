"""Deduplicate demo update events and coalesce bursts into the newest pending run."""
import asyncio
import json
import os
import time

import aiomqtt

from agent.storage import write_json

TOPIC = 'intellithings/demo/home/updated'


class EventQueue:
    def __init__(self, path):
        self.path = path
        try:
            self.data = json.loads(path.read_text())
        except (FileNotFoundError, ValueError):
            self.data = {'seen': [], 'pending': None}

    def accept(self, payload, retained=False):
        if retained:
            return False
        try:
            event = json.loads(payload)
        except (ValueError, UnicodeDecodeError):
            return False
        if (not isinstance(event, dict) or event.get('event') != 'home_updated'
                or not isinstance(event.get('event_id'), str) or not event['event_id']):
            return False
        if event['event_id'] in self.data['seen']:
            return False
        self.data['seen'] = (self.data['seen'] + [event['event_id']])[-512:]
        self.data['pending'] = {'event': event, 'received_at': time.time()}
        write_json(self.path, self.data)
        return True

    def ready(self, now=None):
        item = self.data['pending']
        return item if item and (time.time() if now is None else now) - item['received_at'] >= 2 else None

    def acknowledge(self, event_id):
        item = self.data['pending']
        if item and item['event']['event_id'] == event_id:
            self.data['pending'] = None
            write_json(self.path, self.data)


async def listen(queue):
    while True:
        try:
            async with aiomqtt.Client(
                hostname=os.getenv('MQTT_HOST', '127.0.0.1'),
                port=int(os.getenv('MQTT_PORT', '1883')),
                username=os.getenv('MQTT_USER'), password=os.getenv('MQTT_PASSWORD'),
            ) as client:
                await client.subscribe(TOPIC, qos=1)
                print('Subscribed to ' + TOPIC, flush=True)
                async for message in client.messages:
                    if queue.accept(bytes(message.payload), message.retain):
                        print('Demo event queued: ' + queue.data['pending']['event']['event_id'], flush=True)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            # Avoid printing connection strings or credential-bearing exceptions.
            print('Demo MQTT listener: ' + type(exc).__name__, flush=True)
            await asyncio.sleep(3)
