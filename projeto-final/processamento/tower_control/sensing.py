from array import array
from datetime import datetime, timedelta
import math
import sys


FRESH = timedelta(seconds=4)
ACTIVE_FRESH = timedelta(seconds=3)
MIN_NODES = 2
SILENT_DBFS = -46
ACTIVE_FRAMES = 4
VOICE_DBFS = -42
FIELDS = {
    "schema_version", "room_id", "device_id", "message_id", "session_id", "sensor_mode", "rms_dbfs",
    "voice_activity_detected", "room_version", "sample_seq", "timestamp_utc", "used_in_minutes",
}
SENSOR_FIELDS = FIELDS | {"snr_db", "clipped_fraction"}


def pcm_dbfs(pcm):
    samples = array("h")
    samples.frombytes(pcm)
    if sys.byteorder != "little":
        samples.byteswap()
    if not samples:
        return -120.0
    power = sum(value * value for value in samples) / (len(samples) * 32768**2)
    return 10 * math.log10(power) if power else -120.0


def parse_ambient(room, device, payload, now):
    if not isinstance(payload, dict) or type(payload.get("schema_version")) is not int:
        return None
    version = payload["schema_version"]
    modes = {"PASSIVE_SENSING", "ACTIVE_CAPTURE"} if version == 3 else {"PASSIVE_SENSING"}
    if (version not in {2, 3} or payload.keys() != (SENSOR_FIELDS if version == 3 else FIELDS)
            or payload["room_id"] != room or payload["device_id"] != device
            or not isinstance(payload["sensor_mode"], str) or payload["sensor_mode"] not in modes
            or payload["used_in_minutes"] is not False or type(payload["voice_activity_detected"]) is not bool):
        return None
    if version == 3:
        snr, clipped = payload["snr_db"], payload["clipped_fraction"]
        if (type(snr) not in {int, float} or not -120 <= snr <= 120
                or type(clipped) not in {int, float} or not 0 <= clipped <= 1):
            return None
    if any(not isinstance(payload[key], str) or not 1 <= len(payload[key]) <= 128
           for key in ("message_id", "session_id", "timestamp_utc")):
        return None
    if any(type(payload[key]) is not int or not 0 <= payload[key] < 2**63
           for key in ("room_version", "sample_seq")):
        return None
    level = payload["rms_dbfs"]
    if type(level) not in {int, float} or not -120 <= level <= 0:
        return None
    try:
        made_at = datetime.fromisoformat(payload["timestamp_utc"])
        if not -timedelta(seconds=2) <= now - made_at <= FRESH:
            return None
    except (ValueError, TypeError, OverflowError):
        return None
    return payload


class Monitor:
    def __init__(self):
        self.nodes = {}
        self.frames = {}
        self.turn = None

    def passive(self, device, session, level, vad, now, sequence, version=None):
        previous = self.nodes.get(device)
        if previous is None or previous[0] != session or sequence > previous[4]:
            self.nodes[device] = (session, level, vad, now, sequence, version)

    def active(self, turn, seq, rms, now):
        if self.turn != turn:
            self.frames.clear()
            self.turn = turn
        self.frames[seq] = (rms, now)
        for key in sorted(self.frames)[:-ACTIVE_FRAMES]:
            del self.frames[key]

    def condition(self, state, turn, healthy, now, version=None):
        for device, entry in list(self.nodes.items()):
            if now - entry[3] > FRESH:
                del self.nodes[device]
        if state != "ACTIVE":
            self.nodes.clear()
            self.frames.clear()
            return "OFF", 0
        if not turn:
            self.frames.clear()
            return "AWAITING_SPEAKER", 0
        recent = [status for device, status in self.nodes.items()
                  if healthy.get(device) == status[0] and status[5] == version]
        count = len(recent)
        positions = sorted(self.frames)
        if (turn != self.turn or count < MIN_NODES or len(positions) < ACTIVE_FRAMES
                or positions[-1] - positions[0] != ACTIVE_FRAMES - 1
                or any(now - seen > ACTIVE_FRESH for _, seen in self.frames.values())):
            return "UNKNOWN", count
        if any(level > SILENT_DBFS for level, _ in self.frames.values()):
            return "AUDIO_PRESENT", count
        speech = sum(vad and level >= VOICE_DBFS for _, level, vad, _, _, _ in recent)
        return ("POSSIBLE_CAPTURE_FAILURE" if speech >= MIN_NODES else "NORMAL_SILENCE"), count
