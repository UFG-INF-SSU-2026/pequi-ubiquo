from datetime import datetime, timedelta
from hashlib import sha256
import re


RATE = 16_000
BLOCK_BYTES = 6 * RATE * 2
DRAIN = timedelta(seconds=12)
CLOCK_TOLERANCE = timedelta(seconds=2)
ID = re.compile(r"[0-9a-f]{32}")


def receive(control, room, device, headers, pcm):
    stream, seq, version = (headers.get(field) for field in ("stream_id", "chunk_seq", "room_version"))
    final = headers.get("final")
    identifier = headers.get("message_id")
    if (not isinstance(identifier, str) or not 1 <= len(identifier) <= 128
            or type(headers.get("schema_version")) is not int or headers["schema_version"] != 4
            or headers.get("room_id") != room or headers.get("device_id") != device
            or not isinstance(stream, str) or not ID.fullmatch(stream)
            or not isinstance(version, int) or isinstance(version, bool) or not 0 <= version < 2**63
            or not isinstance(seq, int) or isinstance(seq, bool) or not 0 <= seq < 2**31
            or type(final) is not bool or len(pcm) % 2 or len(pcm) > BLOCK_BYTES):
        return "INVALID"
    try:
        start = datetime.fromisoformat(headers["timestamp_utc"])
        end = datetime.fromisoformat(headers["capture_end_utc"])
        if start.utcoffset() != timedelta(0) or end.utcoffset() != timedelta(0):
            return "INVALID"
        if abs((end - start).total_seconds() - len(pcm) / (2 * RATE)) > .5 or end < start:
            return "INVALID"
    except (KeyError, TypeError, ValueError, OverflowError):
        return "INVALID"
    digest = sha256(pcm).hexdigest()
    with control.store.connection() as conn:
        state = conn.execute("SELECT state FROM rooms WHERE room_id=%s FOR UPDATE", (room,)).fetchone()
        if not state:
            return "REJECTED"
        config = conn.execute(
            """SELECT s.capture_block_samples FROM devices d JOIN sensor_rooms s USING (room_id)
               JOIN ingress_enrollments e USING (room_id,device_id)
               WHERE d.room_id=%s AND d.device_id=%s AND s.multichannel AND d.revoked_at IS NULL
               AND e.broker_revoked_at IS NULL AND e.expires_at > clock_timestamp()
               AND e.broker_provisioned_at IS NOT NULL""", (room, device),
        ).fetchone()
        if not config:
            return "REJECTED"
        limit = config[0] * 2
        if len(pcm) > limit or (not final and len(pcm) != limit):
            return "INVALID"
        key = (room, version, device, stream, seq)
        existing = conn.execute(
            """SELECT digest,captured_at,capture_end,is_last FROM multichannel_chunks
               WHERE (room_id,period,device_id,stream_id,seq)=(%s,%s,%s,%s,%s)""", key,
        ).fetchone()
        if existing:
            return "ALREADY_ADMITTED" if existing == (digest, start, end, final) else "INVALID"
        period = conn.execute(
            "SELECT started_at,ended_at FROM capture_periods WHERE room_id=%s AND version=%s", (room, version),
        ).fetchone()
        now = control.clock()
        if not period or state[0] not in {"ACTIVE", "PAUSED", "FINALIZING"}:
            return "REJECTED"
        began, stopped = period
        if (start < began - CLOCK_TOLERANCE
                or end > (stopped or now) + CLOCK_TOLERANCE
                or (stopped and now >= stopped + DRAIN)):
            return "REJECTED"
        if conn.execute(
            """SELECT 1 FROM multichannel_chunks WHERE room_id=%s AND period=%s AND device_id=%s AND stream_id=%s
               AND ((seq < %s AND is_last) OR (seq > %s AND %s)) LIMIT 1""",
            (*key[:4], seq, seq, final),
        ).fetchone():
            return "INVALID"
        job = conn.execute("SELECT stage FROM room_finalizations WHERE room_id=%s", (room,)).fetchone()
        if job and job[0] != "DRAINING":
            return "REJECTED"
        conn.execute(
            """INSERT INTO multichannel_chunks
               (room_id,period,device_id,stream_id,seq,captured_at,capture_end,is_last,digest,pcm)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""", (*key, start, end, final, digest, pcm),
        )
    return "ADMITTED"
