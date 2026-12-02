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
    fallback_snr_db = 6.0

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
        candidates = {device: sample for device, sample in recent.items() if device != current and self._clear(sample)}
        if current is None:
            self.reset()
            best = max(candidates, key=lambda device: (candidates[device].snr_db, device), default=None)
            return best or next(iter(devices), None)

        active = recent.get(current)
        comparable_active = active if active is not None and self._clear(active) else None
        if comparable_active is None:
            candidates = {device: sample for device, sample in candidates.items()
                          if sample.snr_db >= self.fallback_snr_db}
        if not candidates:
            self.reset()
            return None
        comparable = (device for device, sample in candidates.items()
                      if comparable_active is None
                      or abs(sample.timestamp - comparable_active.timestamp) <= self.window_skew)
        best = max(comparable, key=lambda device: (candidates[device].snr_db, device), default=None)
        if best is None:
            return None
        challenger = candidates[best]
        if comparable_active is not None and challenger.snr_db - comparable_active.snr_db < self.policy.margin_db:
            self.reset()
            return None
        active_sequence = comparable_active.sequence if comparable_active is not None else None
        comparison = (current, devices.get(current), best, challenger.session, version, comparable_active is not None)
        if self.comparison and self.comparison[0] == comparison:
            previous_active, previous_challenger = self.comparison[1:]
            if challenger.sequence > previous_challenger and (active_sequence is None or active_sequence > previous_active):
                consecutive = (challenger.sequence == previous_challenger + 1
                               and (active_sequence is None or active_sequence == previous_active + 1))
                self.wins = self.wins + 1 if consecutive else 1
                self.comparison = (comparison, active_sequence, challenger.sequence)
        else:
            self.comparison = (comparison, active_sequence, challenger.sequence)
            self.wins = 1
        if self.wins >= self.policy.windows and (
            last_change is None or now - last_change >= timedelta(seconds=self.policy.dwell_seconds)
        ):
            self.reset()
            return best
        return None

    def _clear(self, sample):
        return sample.speech and sample.clipped_fraction <= self.policy.max_clipped_fraction
