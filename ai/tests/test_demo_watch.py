"""Demo metadata additions must not strand a long-running watcher."""
import sys
from pathlib import Path
import unittest
from unittest.mock import AsyncMock, Mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from watch_demo import decode, refresh_metadata


class DemoWatchTests(unittest.IsolatedAsyncioTestCase):
    async def test_metadata_reloads_when_demo_adds_fields(self):
        old = {'entities': [{'key': 'kitchen.temperature_c', 'type': 'number'}]}
        new = {'entities': old['entities'] + [{'key': 'outside.weather_condition', 'type': 'enum', 'options': ['clear', 'rain']}]}
        response = Mock()
        response.json.return_value = new
        client = Mock(get=AsyncMock(return_value=response))
        meta = await refresh_metadata(client, 'http://demo', old, {'v': [22, 1]})
        client.get.assert_awaited_once_with('http://demo/api/meta')
        self.assertEqual(decode(meta, {'v': [22, 1]})['kitchen']['temperature_c'], 22)
        self.assertEqual(decode(meta, {'v': [22, 1]})['outside']['weather_condition'], 'rain')

    async def test_unchanged_shape_reuses_metadata(self):
        meta = {'entities': []}
        client = Mock(get=AsyncMock())
        self.assertIs(await refresh_metadata(client, 'http://demo', meta, {'v': []}), meta)
        client.get.assert_not_awaited()

    def test_mismatched_snapshot_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'count mismatch'):
            decode({'entities': []}, {'v': [22]})
