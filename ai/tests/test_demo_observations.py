"""Read-only v1.4 discovery, state-scoped weather, and bounded demo cycles."""
import asyncio
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from register_demo_observations import definitions
from agent import pipeline, demo_state


class ObservationTests(unittest.TestCase):
    def test_all_additions_are_read_only_with_correct_units_and_lock_polarity(self):
        records = definitions()
        self.assertEqual(len(records), 55)
        configs = {c['default_entity_id']:c for _,c,_ in records}
        self.assertEqual(len(configs), 55)
        self.assertTrue(all('command_topic' not in c for c in configs.values()))
        self.assertEqual(configs['sensor.intellithings_demo_outside_temperature_c']['unit_of_measurement'], '°C')
        self.assertEqual(configs['sensor.intellithings_demo_outside_wind_speed_kmh']['unit_of_measurement'], 'km/h')
        self.assertNotIn('unit_of_measurement', configs['sensor.intellithings_demo_outside_aqi'])
        lock = configs['binary_sensor.intellithings_demo_home_back_door_locked']
        self.assertEqual((lock['payload_on'],lock['payload_off']), ('False','True'))
        self.assertIn('tornado_warning',configs['sensor.intellithings_demo_outside_weather_alert']['options'])

    def test_hazard_is_not_hidden_by_an_existing_request(self):
        intent = {'state_id':'one','requests':[{'room':'kitchen','text':'AI requests · Kitchen fan: off → on'}]}
        text = demo_state.spotlight('kitchen', {'smoke_detected':True,'co_ppm':200}, 'one', intent)
        self.assertTrue(text.startswith('Attention'))
        self.assertIn('Smoke alarm',text)
        self.assertIn('200 ppm',text)
        self.assertIn('Water leak',demo_state.spotlight('laundry',{'water_leak':True},'one',{}))


class DemoBudgetTests(unittest.IsolatedAsyncioTestCase):
    async def test_outdoor_context_only_follows_matching_state(self):
        for state_id in ['one','other']:
            with tempfile.TemporaryDirectory() as directory:
                root=Path(directory)
                args=SimpleNamespace(collect_only=False,url='test',timeout=60,output_dir=root,
                    prompt_file=root/'prompt',llm_timeout=45,max_tokens=2048)
                outdoor={'observations':{'temperature_c':{'value':-12,'unit':'°C'}}}
                with patch.dict('os.environ',{'DEMO_STATE_WATCH_ENABLED':'1'},clear=True), \
                     patch.object(demo_state,'current_id',return_value='one'), \
                     patch.object(demo_state,'read',return_value={'state_id':state_id,'outdoor_context':outdoor}), \
                     patch.object(pipeline,'collect_snapshot',AsyncMock(return_value={'context':'data','fetched_at':'now'})), \
                     patch.object(pipeline,'set_thinking_state',AsyncMock(return_value=True)), \
                     patch.object(pipeline,'run_inference',AsyncMock(return_value=0)) as run:
                    self.assertEqual(await pipeline.run_cycle(args),0)
                snapshot=run.call_args.args[0]
                if state_id=='one': self.assertEqual(snapshot['outdoor_context'],outdoor)
                else: self.assertNotIn('outdoor_context',snapshot)
                self.assertLess(run.call_args.args[5],12)

    async def test_timeout_cancels_work_and_records_failure(self):
        cancelled=[]
        async def slow(*args,**kwargs):
            try: await asyncio.sleep(1)
            finally: cancelled.append(True)
        real_timeout=asyncio.timeout
        with tempfile.TemporaryDirectory() as directory, \
             patch.dict('os.environ',{'DEMO_STATE_WATCH_ENABLED':'1'}), \
             patch.object(pipeline,'_run_cycle',side_effect=slow), \
             patch.object(pipeline.asyncio,'timeout',side_effect=lambda seconds:real_timeout(.01)):
            root=Path(directory)
            self.assertEqual(await pipeline.run_cycle(SimpleNamespace(collect_only=False,output_dir=root)),1)
            self.assertEqual(json.loads((root/'mqtt_status.json').read_text())['reason'],'demo_cycle_budget_exceeded')
            self.assertFalse(json.loads((root/'cycle_status.json').read_text())['ok'])
        self.assertEqual(cancelled,[True])
