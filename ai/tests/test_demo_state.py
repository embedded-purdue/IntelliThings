import json
import sys
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent import demo_state, demo_intents
from agent import inference
from agent.storage import write_json, timestamp


class SpotlightTests(unittest.TestCase):
    def test_watcher_heartbeat_expiry_invalidates_current_snapshot(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            "os.environ", {"XDG_STATE_HOME": directory, "DEMO_STATE_WATCH_ENABLED": "1"}
        ):
            write_json(demo_state.state_dir() / "demo_cycle.json", {"state_id": "one"})
            write_json(
                demo_state.state_dir() / "demo_watch_health.json",
                {"seen_at": "2000-01-01T00:00:00+00:00"},
            )
            self.assertIsNone(demo_state.current_id())
            write_json(
                demo_state.state_dir() / "demo_watch_health.json",
                {"seen_at": timestamp()},
            )
            self.assertEqual(demo_state.current_id(), "one")

    def test_normal_states_hidden_and_noteworthy_states_specific(self):
        self.assertEqual(
            demo_state.spotlight("kitchen", {"microwave_on": False}, "new", {}),
            "No active alert",
        )
        self.assertEqual(
            demo_state.spotlight("garage", {"door_open": False}, "new", {}),
            "No active alert",
        )
        self.assertIn(
            "Garage door open",
            demo_state.spotlight("garage", {"door_open": True}, "new", {}),
        )
        self.assertEqual(
            demo_state.noteworthy(
                "living_room", {"window_open": True, "ac_mode": "off"}
            ),
            [],
        )
        self.assertTrue(
            demo_state.noteworthy(
                "living_room", {"window_open": True, "ac_mode": "cool"}
            )
        )

    def test_new_snapshot_expires_old_request(self):
        intent = {
            "state_id": "old",
            "room": "kitchen",
            "text": "AI requests · Kitchen fan → on",
        }
        self.assertTrue(
            demo_state.spotlight("kitchen", {}, "old", intent).startswith("AI requests")
        )
        self.assertEqual(
            demo_state.spotlight("kitchen", {}, "new", intent), "No active alert"
        )
        self.assertEqual(
            demo_state.spotlight("garage", {}, "old", intent), "No active alert"
        )

    def test_multiple_current_requests_are_preserved(self):
        intent = {
            "state_id": "current",
            "requests": [
                {"room": "kitchen", "text": "AI requests · Kitchen fan → on"},
                {"room": "kitchen", "text": "AI requests · Kitchen oven → off"},
            ],
        }
        text = demo_state.spotlight("kitchen", {}, "current", intent)
        self.assertIn("fan → on", text)
        self.assertIn("oven → off", text)

    def test_intent_storage_replaces_same_target_and_separates_snapshots(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            "os.environ", {"XDG_STATE_HOME": directory}
        ):

            def record(entity, value, state="one"):
                demo_state.record_intent(
                    {
                        "state_id": state,
                        "room": "kitchen",
                        "entity_id": entity,
                        "text": value,
                    }
                )

            record("fan", "on")
            record("oven", "off")
            record("fan", "off")
            self.assertEqual(len(demo_state.read("demo_intent.json")["requests"]), 2)
            record("fan", "on", "two")
            self.assertEqual(len(demo_state.read("demo_intent.json")["requests"]), 1)


class StaleRequestTests(unittest.IsolatedAsyncioTestCase):
    async def test_stale_snapshot_never_reaches_model(self):
        with patch.object(demo_state, "current_id", return_value="new"):
            with self.assertRaisesRegex(ValueError, "snapshot changed"):
                await inference.infer(
                    {"demo_state_id": "old"},
                    Path("/tmp"),
                    Path("/missing-prompt"),
                    "key",
                    "model",
                    5,
                    100,
                )

    async def test_stale_snapshot_cannot_write_helper(self):
        controls = [
            {
                "entity_id": "switch.requested_fan",
                "domain": "switch",
                "demo_state_id": "old",
            }
        ]
        with patch.object(demo_state, "current_id", return_value="new"), patch.object(
            demo_intents, "client"
        ) as client:
            with self.assertRaisesRegex(ValueError, "stale"):
                await demo_intents.execute(
                    {"entity_id": "switch.requested_fan", "value": "on"}, controls
                )
            client.assert_not_called()
