"""Requested-state tool can only target its typed intent helpers, never observations."""
import sys
import unittest
import tempfile
import json
from unittest.mock import AsyncMock, patch
from contextlib import asynccontextmanager
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent.demo_intents import service_call
from agent.controls import Controller
from agent import demo_intents
from agent import inference
from fixtures import ROOM_SUMMARIES

CONTROLS = [
    {'entity_id': 'switch.requested_fan', 'domain': 'switch'},
    {'entity_id': 'select.requested_ac', 'domain': 'select', 'options': ['off', 'cool']},
    {'entity_id': 'number.requested_temp', 'domain': 'number', 'min': 16, 'max': 30},
]

class IntentTests(unittest.TestCase):
    def test_reason_is_required_bounded_and_plain_single_line(self):
        for reason in [None, '', '   ', 'x'*131, 'line\nbreak', 123]:
            with self.subTest(reason=reason), self.assertRaises(ValueError):
                service_call({'entity_id':'switch.requested_fan', 'value':'on', 'reason':reason}, CONTROLS)
        with self.assertRaises(ValueError):
            service_call({'entity_id':'switch.requested_fan', 'value':'on'}, CONTROLS)

    def test_typed_calls(self):
        for entity, value, service in [('switch.requested_fan', 'on', 'turn_on'),
                ('switch.requested_fan', 'off', 'turn_off'),
                ('select.requested_ac', 'cool', 'select_option'),
                ('number.requested_temp', '22.5', 'set_value')]:
            target, method, data = service_call({'entity_id': entity, 'reason': 'Occupied room needs ventilation.', 'value': value}, CONTROLS)
            self.assertEqual(method, service)
            self.assertEqual(data['entity_id'], entity)

    def test_rejects_real_targets_and_invalid_values(self):
        cases = [('switch.actual_fan', 'on'), ('sensor.actual_temperature', '23'),
                 ('switch.requested_fan', 'toggle'), ('select.requested_ac', 'heat'),
                 ('number.requested_temp', '100'), ('number.requested_temp', 'nan'),
                 ('number.requested_temp', 'inf')]
        for entity, value in cases:
            with self.subTest(entity=entity, value=value), self.assertRaises(ValueError):
                service_call({'entity_id': entity, 'reason': 'Occupied room needs ventilation.', 'value': value}, CONTROLS)
        with self.assertRaises(ValueError):
            service_call({'entity_id': 'switch.requested_fan', 'reason': 'Occupied room needs ventilation.', 'value': 'on', 'area': 'all'}, CONTROLS)


class IntentControllerTests(unittest.IsolatedAsyncioTestCase):
    async def test_available_demo_readings_take_precedence_over_missing_legacy(self):
        context = ("Live Context:\n- names: IntelliThings Bedroom Temperature\n"
                   "  domain: sensor\n  state: unavailable\n  areas: Bedroom\n"
                   "- names: IntelliThings Demo Master Bedroom Temperature\n"
                   "  domain: sensor\n  state: '22'\n  areas: Bedroom\n")
        @asynccontextmanager
        async def connect(*args):
            yield AsyncMock()
        complete = AsyncMock(return_value={'content': json.dumps({
            'summary': 'Demo readings available', 'room_summaries': ROOM_SUMMARIES})})
        with tempfile.TemporaryDirectory() as directory, \
             patch.dict('os.environ', {'DEMO_INTENTS_ENABLED': '1'}), \
             patch.object(demo_intents, 'discover', AsyncMock(return_value=(CONTROLS, []))), \
             patch.object(inference, 'connect', connect), \
             patch.object(inference, 'complete', complete):
            prompt = Path(directory) / 'prompt.txt'
            prompt.write_text('Summarize readings')
            await inference.infer({'context': context, 'fetched_at': 'now'}, Path(directory),
                                  prompt, 'key', 'model', 5, 2048, 'test', 'token')
            sent = json.loads(complete.call_args.args[2][1]['content'])
            self.assertNotIn('unavailable', sent['context'])
            self.assertNotIn('Demo Master Bedroom', sent['context'])  # grouped below, not duplicated
            self.assertEqual(sent['available_observations_by_room']['bedroom'][0]['state'], '22')

    async def test_intent_mode_disables_legacy_tools_and_journals_request(self):
        session = AsyncMock()
        with tempfile.TemporaryDirectory() as directory, \
             patch.dict('os.environ', {'DEMO_INTENTS_ENABLED': '1'}), \
             patch.object(demo_intents, 'discover', AsyncMock(return_value=(CONTROLS, [{'type': 'function'}]))), \
             patch.object(demo_intents, 'execute', AsyncMock(return_value={
                 'status': 'intent_recorded', 'actual_device_changed': False})) as execute:
            controller = Controller(session, Path(directory))
            await controller.discover({'fetched_at': 'now', 'context': ''})
            session.list_tools.assert_not_called()
            self.assertEqual(controller.inventory['visible_actuators'], [])
            call = {'id': 'intent-1', 'function': {'name': demo_intents.TOOL, 'arguments': json.dumps({
                'entity_id': 'switch.requested_fan', 'reason': 'Occupied room needs ventilation.', 'value': 'on'})}}
            result = await controller.execute(call)
            self.assertFalse(result['actual_device_changed'])
            self.assertEqual(controller.actions[0]['status'], 'intent_recorded')
            session.call_tool.assert_not_called()
            with self.assertRaises(ValueError):
                await controller.execute(call)
            execute.assert_awaited_once()


class NoChangeTests(unittest.IsolatedAsyncioTestCase):
    async def test_matching_observations_skip_without_contacting_ha(self):
        cases = [('switch', False, 'off'), ('switch', True, 'on'),
                 ('select', 'cool', 'cool'), ('number', 22, '22.0')]
        for domain, observed, target in cases:
            with self.subTest(domain=domain, observed=observed):
                control={'entity_id':domain+'.target','domain':domain,'room':'kitchen',
                         'key':'setting','demo_state_id':'one','options':['off','cool'],'min':16,'max':30}
                snapshot={'state_id':'one','rooms':{'kitchen':{'setting':observed}}}
                with patch.object(demo_intents.demo_state,'current_id',return_value='one'), \
                     patch.object(demo_intents.demo_state,'read',return_value=snapshot), \
                     patch.object(demo_intents,'client') as client, \
                     patch.object(demo_intents.demo_state,'record_intent') as record:
                    result=await demo_intents.execute({'entity_id':control['entity_id'],'reason': 'Occupied room needs ventilation.', 'value':target},[control])
                self.assertEqual(result['status'],'skipped_no_change')
                client.assert_not_called();record.assert_not_called()

    async def test_existing_snapshot_action_is_not_repeated_or_reversed(self):
        control={'entity_id':'switch.target','domain':'switch','room':'kitchen','key':'fan_on','demo_state_id':'one'}
        snapshot={'state_id':'one','rooms':{'kitchen':{'fan_on':False}}}
        previous={'state_id':'one','requests':[{'entity_id':'switch.target','requested_value':'on'}]}
        with patch.object(demo_intents.demo_state,'current_id',return_value='one'), \
             patch.object(demo_intents.demo_state,'read',side_effect=lambda name:snapshot if name=='demo_cycle.json' else previous), \
             patch.object(demo_intents,'client') as client:
            result=await demo_intents.execute({'entity_id':'switch.target','reason': 'Occupied room needs ventilation.', 'value':'on'},[control])
        self.assertEqual(result['status'],'skipped_duplicate')
        client.assert_not_called()

    async def test_matching_historical_helper_does_not_block_a_real_new_change(self):
        from types import SimpleNamespace
        control={'entity_id':'switch.target','domain':'switch','room':'kitchen','key':'fan_on',
                 'demo_state_id':'new','requested_state':'on','label':'Kitchen Fan'}
        snapshot={'state_id':'new','rooms':{'kitchen':{'fan_on':False}}}
        previous={'state_id':'old','requests':[{'entity_id':'switch.target','requested_value':'on'}]}
        response=SimpleNamespace(raise_for_status=lambda:None,json=lambda:{'state':'on'})
        ha=AsyncMock();ha.post.return_value=response;ha.get.return_value=response
        context=AsyncMock();context.__aenter__.return_value=ha
        with patch.object(demo_intents.demo_state,'current_id',return_value='new'), \
             patch.object(demo_intents.demo_state,'read',side_effect=lambda name:snapshot if name=='demo_cycle.json' else previous), \
             patch.object(demo_intents.demo_state,'record_intent') as record, \
             patch.object(demo_intents,'client',return_value=context):
            result=await demo_intents.execute({'entity_id':'switch.target','reason': 'Occupied room needs ventilation.', 'value':'on'},[control])
        self.assertEqual(result['status'],'intent_recorded')
        self.assertIn('off → on',record.call_args.args[0]['text'])
        self.assertEqual(record.call_args.args[0]['reason'], 'Occupied room needs ventilation.')
        self.assertEqual(result['reason'], 'Occupied room needs ventilation.')
        self.assertNotIn('reason', ha.post.call_args_list[0].kwargs['json'])
        self.assertEqual(ha.post.call_args_list[0].args[0],'/api/services/switch/turn_on')
