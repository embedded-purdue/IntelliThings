"""Register demo v1.4 read-only observations; --publish applies MQTT discovery and Assist exposure."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time
import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / 'ai/config/demo_v1_4_fields.json'


def definitions():
    records = []
    for field in json.loads(CONFIG.read_text())['fields']:
        room, key = field['key'].split('.')
        domain = 'binary_sensor' if field['type'] == 'bool' else 'sensor'
        uid = f'intellithings_demo_{room}_{key}'
        config = {
            'name': 'IntelliThings Demo ' + room.replace('_', ' ').title() + ' ' + field['label'],
            'unique_id': uid, 'default_entity_id': domain + '.' + uid,
            'state_topic': 'intellithings/demo/' + room,
            'value_template': '{{ value_json.' + key + ' }}',
            'availability_topic': 'intellithings/demo/status',
            'payload_available': 'online', 'payload_not_available': 'offline',
            'qos': 1,
        }
        if domain == 'binary_sensor':
            # HA lock class means ON=unlocked, unlike the demo locked boolean.
            config.update(payload_on='False' if key.endswith('_locked') else 'True',
                          payload_off='True' if key.endswith('_locked') else 'False')
        elif field['type'] == 'enum':
            config.update(device_class='enum', options=field['options'])
        elif field.get('unit') and field.get('device_class') != 'aqi':
            config['unit_of_measurement'] = field['unit']
        if field.get('device_class'):
            config['device_class'] = field['device_class']
        records.append((f'homeassistant/{domain}/{uid}/config', config, room))
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--publish', action='store_true')
    args = parser.parse_args()
    records = definitions()
    print(f'{len(records)} read-only observation entities; no command topics')
    if not args.publish:
        return
    load_dotenv(ROOT / '.env')
    base, token = os.environ['HA_BASE_URL'].rstrip('/'), os.environ['HA_LONG_LIVED_TOKEN']
    with httpx.Client(base_url=base, headers={'Authorization': 'Bearer '+token}, timeout=10) as ha:
        for topic, config, room in records:
            r = ha.post('/api/services/mqtt/publish', json={'topic':topic, 'payload':json.dumps(config), 'qos':1, 'retain':True})
            r.raise_for_status()
        ids = {c['default_entity_id'] for _, c, _ in records}
        for _ in range(20):
            response = ha.get('/api/states');response.raise_for_status()
            states = {e['entity_id']:e for e in response.json()}
            if ids <= states.keys(): break
            time.sleep(.5)
        else: raise RuntimeError('Some discovery entities did not appear: '+str(ids-states.keys()))
    code = '''
import asyncio,json,sys,aiohttp
async def main():
 d=json.load(sys.stdin)
 async with aiohttp.ClientSession() as s:
  async with s.ws_connect(d['base']+'/api/websocket') as w:
   await w.receive_json(); await w.send_json({'type':'auth','access_token':d['token']})
   if (await w.receive_json())['type']!='auth_ok': raise RuntimeError('Authentication failed')
   seq=0
   async def command(kind,**kwargs):
    nonlocal seq
    seq+=1;await w.send_json({'id':seq,'type':kind,**kwargs})
    while True:
     r=await w.receive_json()
     if r.get('id')!=seq:continue
     if not r.get('success'):raise RuntimeError(str(r.get('error')))
     return r.get('result')
   areas={a['name'].lower():a['area_id'] for a in await command('config/area_registry/list')}
   for entity,room in d['entities']:
    if room not in ('home','outside'):
     label='bedroom' if room=='master_bedroom' else room.replace('_',' ')
     if label not in areas:raise RuntimeError('Missing HA room: '+label)
     await command('config/entity_registry/update',entity_id=entity,area_id=areas[label])
    await command('homeassistant/expose_entity',entity_ids=[entity],assistants=['conversation'],should_expose=True)
 print('Verified all observation entities; assigned room areas and exposed to Assist.')
asyncio.run(main())
'''
    subprocess.run(['docker','exec','-i','homeassistant','python','-c',code], input=json.dumps({
        'base':base,'token':token,'entities':[(c['default_entity_id'],room) for _,c,room in records]}),text=True,check=True)


if __name__ == '__main__':
    main()
