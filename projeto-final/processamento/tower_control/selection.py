from dataclasses import dataclass
from datetime import datetime, timedelta
import math


@dataclass(frozen=True)
class SelectionPolicy:
    margin_db: float = 3.0
    windows: int = 3
    dwell_seconds: float = 5.0
    max_clipped_fraction: float = 0.03

    def __post_init__(self):
        if (not math.isfinite(self.margin_db) or self.margin_db <= 0 or self.windows < 1
                or not math.isfinite(self.dwell_seconds) or self.dwell_seconds < 0
                or not 0 <= self.max_clipped_fraction <= 1):
            raise ValueError("Parâmetros de seleção de microfone inválidos")


@dataclass(frozen=True)
class Reading:
    session: str
    version: int
    sequence: int
    timestamp: datetime
    speech: bool
    snr_db: float
    clipped_fraction: float

    @classmethod
    def from_payload(cls, payload, now):
        return cls(payload["session_id"], payload["room_version"], payload["sample_seq"],
                   min(now, datetime.fromisoformat(payload["timestamp_utc"])),
                   payload["voice_activity_detected"], payload["snr_db"], payload["clipped_fraction"])


class SourceSelection:
    freshness = timedelta(seconds=3)
    window_skew = timedelta(milliseconds=850)

    def __init__(self, policy):
        self.policy = policy
        self.readings = {}
        self.comparison = None
        self.wins = 0

    def record(self, device, sample):
        previous = self.readings.get(device)
        if previous and previous.session == sample.session and previous.sequence >= sample.sequence:
            return False
        self.readings[device] = sample
        return True

    def reset(self):
        self.comparison = None
        self.wins = 0

    def choose(self, current, devices, version, now, last_change):
        recent = {
            device: sample for device, sample in self.readings.items()
            if devices.get(device) == sample.session and sample.version == version
            and now - sample.timestamp <= self.freshness
        }
        active = recent.get(current)
        candidates = {device: sample for device, sample in recent.items() if device != current and self._clear(sample)}
        comparable = (device for device, sample in candidates.items()
                      if active is None or abs(sample.timestamp - active.timestamp) <= self.window_skew)
        best = max(comparable, key=lambda device: (recent[device].snr_db, device), default=None)
        if current is None:
            self.reset()
            return best or next(iter(devices), None)
        if active is None or not candidates:
            self.reset()
            return None
        if best is None:
            return None
        challenger = recent[best]
        active_score = active.snr_db if self._clear(active) else -120
        if challenger.snr_db - active_score < self.policy.margin_db:
            self.reset()
            return None
        common = (current, active.session, best, challenger.session, version)
        if self.comparison and self.comparison[:5] == common:
            a, b = self.comparison[5:]
            if active.sequence > a and challenger.sequence > b:
                self.wins = self.wins + 1 if (active.sequence, challenger.sequence) == (a + 1, b + 1) else 1
                self.comparison = (*common, active.sequence, challenger.sequence)
        else:
            self.comparison = (*common, active.sequence, challenger.sequence)
            self.wins = 1
        if self.wins >= self.policy.windows and (
            last_change is None or now - last_change >= timedelta(seconds=self.policy.dwell_seconds)
        ):
            self.reset()
            return best
        return None

    def _clear(self, sample):
        return sample.speech and sample.clipped_fraction <= self.policy.max_clipped_fraction
