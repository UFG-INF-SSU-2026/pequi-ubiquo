import unittest
from datetime import datetime, timedelta, timezone

from tower_control.sensing import Monitor, parse_ambient, pcm_dbfs


class SensingTests(unittest.TestCase):
    def test_requires_two_recent_healthy_nodes_and_contiguous_active_silence(self):
        now = datetime.now(timezone.utc)
        monitor = Monitor()
        self.assertEqual(monitor.condition("ACTIVE", None, {"b", "c"}, now), ("AWAITING_SPEAKER", 0))
        self.assertEqual(monitor.condition("ACTIVE", "turn", {"b", "c"}, now), ("UNKNOWN", 0))
        for seq in range(4):
            monitor.active("turn", seq, -90, now)
        monitor.passive("b", "session-b", -25, True, now, 1)
        self.assertEqual(monitor.condition("ACTIVE", "turn", {"b": "session-b", "c": "session-c"}, now), ("UNKNOWN", 1))
        monitor.passive("c", "session-c", -28, False, now, 1)
        self.assertEqual(monitor.condition("ACTIVE", "turn", {"b": "session-b", "c": "session-c"}, now),
                         ("NORMAL_SILENCE", 2))
        monitor.passive("c", "session-c", -28, True, now, 2)
        self.assertEqual(monitor.condition("ACTIVE", "turn", {"b": "session-b", "c": "session-c"}, now),
                         ("POSSIBLE_CAPTURE_FAILURE", 2))
        monitor.active("turn", 4, -20, now)
        self.assertEqual(monitor.condition("ACTIVE", "turn", {"b": "session-b", "c": "session-c"}, now),
                         ("AUDIO_PRESENT", 2))
        self.assertEqual(monitor.condition("ACTIVE", "turn", {"b": "session-b", "c": "session-c"},
                                           now + timedelta(seconds=6)), ("UNKNOWN", 0))

    def test_checks_telemetry_shape_clock_and_pcm_scale(self):
        now = datetime.now(timezone.utc)
        record = {"schema_version": 2, "room_id": "r", "device_id": "a", "message_id": "m", "session_id": "s",
                  "sensor_mode": "PASSIVE_SENSING", "rms_dbfs": -24.3, "voice_activity_detected": True,
                  "room_version": 3, "sample_seq": 1, "timestamp_utc": now.isoformat(), "used_in_minutes": False}
        self.assertEqual(parse_ambient("r", "a", record, now), record)
        self.assertIsNone(parse_ambient("r", "a", {**record, "pcm": "bytes"}, now))
        self.assertIsNone(parse_ambient("r", "b", record, now))
        self.assertIsNone(parse_ambient("r", "a", record, now + timedelta(seconds=6)))
        self.assertEqual(pcm_dbfs(bytes(16000)), -120)
        self.assertAlmostEqual(pcm_dbfs(b"\0\x40" * 8000), -6.02, places=2)
