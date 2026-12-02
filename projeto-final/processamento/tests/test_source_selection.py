from datetime import datetime, timedelta, timezone
import unittest

from tower_control.selection import Reading, SelectionPolicy, SourceSelection


class SourceSelectionTests(unittest.TestCase):
    def setUp(self):
        self.start = datetime(2026, 11, 30, tzinfo=timezone.utc)
        self.devices = {"a": "first", "b": "second"}
        self.selector = SourceSelection(SelectionPolicy())

    def readings(self, sequence, first, second, *, clipped=0.0):
        now = self.start + timedelta(seconds=sequence)
        self.selector.record("a", Reading("first", 2, sequence, now, True, first, 0.0))
        self.selector.record("b", Reading("second", 2, sequence, now, True, second, clipped))
        return now

    def choice(self, now, current="a"):
        return self.selector.choose(current, self.devices, 2, now, self.start)

    def test_oscillation_then_sustained_advantage(self):
        for sequence, quality in enumerate((20.5, 19.9, 23.2, 22.9, 23.1, 20.2)):
            self.assertIsNone(self.choice(self.readings(sequence, 20, quality)))
        for sequence in (6, 7):
            now = self.readings(sequence, 20, 27)
            self.assertIsNone(self.choice(now))
            self.assertIsNone(self.choice(now), "a mesma evidência não é uma janela nova")
        self.assertEqual(self.choice(self.readings(8, 20, 27)), "b")

    def test_interval_saturation_and_fallback(self):
        for sequence in (0, 1, 2, 3, 4):
            self.assertIsNone(self.choice(self.readings(sequence, 20, 29)))
        self.assertEqual(self.choice(self.readings(5, 20, 29)), "b")
        for sequence in (6, 7, 8):
            self.assertIsNone(self.choice(self.readings(sequence, 20, 32, clipped=0.20)))
        self.devices.pop("a")
        self.assertEqual(self.choice(self.readings(9, 0, 22), current=None), "b")

    def test_missing_and_expired_windows_do_not_count(self):
        self.assertIsNone(self.choice(self.readings(5, 10, 25)))
        self.assertIsNone(self.choice(self.readings(7, 10, 25)))
        self.assertIsNone(self.choice(self.readings(8, 10, 25)))
        self.assertIsNone(self.choice(self.start + timedelta(seconds=13)))
        self.assertIsNone(self.choice(self.readings(14, 10, 25)))

    def test_passive_speech_can_take_over_when_holder_is_silent_or_missing(self):
        for holder in self.devices:
            for offset in (None, timedelta(seconds=1)):
                with self.subTest(holder=holder, offset=offset):
                    self.selector = SourceSelection(SelectionPolicy())
                    challenger = next(device for device in self.devices if device != holder)
                    for sequence in (3, 4, 5):
                        now = self.start + timedelta(seconds=sequence)
                        if offset is not None:
                            self.selector.record(holder, Reading(self.devices[holder], 2, sequence, now - offset,
                                                                 False, 0, 0))
                        self.selector.record(challenger, Reading(self.devices[challenger], 2, sequence, now,
                                                                  True, 19, 0))
                        expected = challenger if sequence == 5 else None
                        self.assertEqual(self.choice(now, current=holder), expected)
                        if expected is None:
                            self.assertIsNone(self.choice(now, current=holder))

    def test_fallback_rejects_stale_sessions_gaps_and_weak_readings(self):
        for sequence, session, quality in ((3, "second", 19), (4, "second", 1), (5, "second", 19),
                                            (6, "retired", 19), (7, "second", 19), (9, "second", 19),
                                            (10, "second", 19)):
            now = self.start + timedelta(seconds=sequence)
            self.selector.record("b", Reading(session, 2, sequence, now, True, quality, 0))
            self.assertIsNone(self.choice(now))
        now += timedelta(seconds=1)
        self.selector.record("b", Reading("second", 2, 11, now, True, 19, 0))
        self.assertEqual(self.choice(now), "b")
