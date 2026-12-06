"""Typed, allowlisted HA requests for the demo; never modify observed device states."""
import asyncio
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import httpx

CONFIG = Path(__file__).resolve().parents[1] / 'config/demo_intents.json'
TOOL = 'request_demo_device_change'


async def discover():
    if not CONFIG.exists():
        return [], []
    controls = json.loads(CONFIG.read_text())['controls']
    async with client() as ha:
        response = await ha.get('/api/states')
        response.raise_for_status()
        states = {e['entity_id']: e for e in response.json()}
    available = [{**c, 'requested_state': states[c['entity_id']]['state']}
                 for c in controls if c['entity_id'] in states
                 and states[c['entity_id']]['state'] != 'unavailable']
    if not available:
        return [], []
    return available, [{'type': 'function', 'function': {
        'name': TOOL,
        'description': 'Record a requested demo device state in Home Assistant. This records intent only: the demo master and observed sensor values do not change.',
        'parameters': {'type': 'object', 'additionalProperties': False,
            'required': ['entity_id', 'value'], 'properties': {
                'entity_id': {'type': 'string', 'enum': [c['entity_id'] for c in available]},
                'value': {'type': 'string', 'description': 'on/off for switches, exact option for selects, or a decimal number within the configured limits.'}}}}}]


def client():
    return httpx.AsyncClient(base_url=os.environ['HA_BASE_URL'].rstrip('/'),
        headers={'Authorization': 'Bearer ' + os.environ['HA_LONG_LIVED_TOKEN']}, timeout=8)


def service_call(args, controls):
    if not isinstance(args, dict) or set(args) != {'entity_id', 'value'}:
        raise ValueError('Exact entity_id and value are required')
    control = next((c for c in controls if c['entity_id'] == args['entity_id']), None)
    if not control or not isinstance(args['value'], str):
        raise ValueError('Unknown requested-state target or invalid value')
    value = args['value']
    data = {'entity_id': control['entity_id']}
    if control['domain'] == 'switch':
        if value not in ('on', 'off'):
            raise ValueError('Switch value must be on or off')
        service = 'turn_' + value
    elif control['domain'] == 'select':
        if value not in control['options']:
            raise ValueError('Value is not a configured option')
        service = 'select_option'
        data['option'] = value
    else:
        number = float(value)
        if not control['min'] <= number <= control['max']:
            raise ValueError('Requested value is outside configured limits')
        service = 'set_value'
        data['value'] = number
    return control, service, data


async def execute(args, controls):
    control, service, data = service_call(args, controls)
    async with client() as ha:
        response = await ha.post(f'/api/services/{control["domain"]}/{service}', json=data)
        response.raise_for_status()
        for _ in range(10):
            response = await ha.get('/api/states/' + control['entity_id'])
            response.raise_for_status()
            state = response.json()['state']
            equal = state == args['value']
            if control['domain'] == 'number':
                try:
                    equal = abs(float(state) - float(args['value'])) < 0.001
                except ValueError:
                    equal = False
            if equal:
                now = datetime.now(timezone.utc)
                text = (f"Requested {now:%H:%M} UTC: {control['label']} → "
                        f"{args['value']}{control.get('unit', '')}")
                result = await ha.post('/api/services/mqtt/publish', json={
                    'topic': f"intellithings/ai/intents/{control['room']}",
                    'payload': json.dumps({'text': text, 'ts': now.isoformat()}), 'qos': 1, 'retain': True})
                result.raise_for_status()
                return {'status': 'intent_recorded', 'entity_id': control['entity_id'],
                        'requested_value': state, 'actual_device_changed': False}
            await asyncio.sleep(0.2)
    raise TimeoutError('Home Assistant did not confirm the requested-state helper; do not claim the physical device changed')
