import json
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent.demo_events import EventQueue


class DemoEventTests(unittest.TestCase):
    def test_duplicates_retention_delay_and_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'events.json'
            queue = EventQueue(path)
            payload = json.dumps({'event': 'home_updated', 'event_id': 'boot-7-update-12'})
            self.assertFalse(queue.accept(payload, retained=True))
            self.assertFalse(queue.accept('{broken'))
            self.assertFalse(queue.accept('[]'))
            self.assertTrue(queue.accept(payload))
            received = queue.data['pending']['received_at']
            self.assertIsNone(queue.ready(received + 1))
            self.assertIsNotNone(queue.ready(received + 2))
            restored = EventQueue(path)
            self.assertFalse(restored.accept(payload))
            self.assertEqual(restored.data['pending']['event']['event_id'], 'boot-7-update-12')

    def test_mid_cycle_events_coalesce_and_old_ack_does_not_drop_new_event(self):
        with tempfile.TemporaryDirectory() as directory:
            queue = EventQueue(Path(directory) / 'events.json')
            for event_id in ['first', 'second', 'third']:
                self.assertTrue(queue.accept(json.dumps({'event': 'home_updated', 'event_id': event_id})))
            queue.acknowledge('first')
            self.assertEqual(queue.data['pending']['event']['event_id'], 'third')
            queue.acknowledge('third')
            self.assertIsNone(queue.data['pending'])
