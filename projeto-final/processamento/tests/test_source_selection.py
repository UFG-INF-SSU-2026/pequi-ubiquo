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
