from datetime import datetime, timedelta
from hashlib import sha256
from uuid import uuid4

from psycopg.rows import dict_row


SAMPLES_PER_FRAME = 8000
FRAME_BYTES = SAMPLES_PER_FRAME * 2
MAX_SEQUENCE = (2**63 - 1) // SAMPLES_PER_FRAME - 1
REPLAY_WINDOW = timedelta(seconds=30)
EXCHANGE = "tower.audio.ex"
ROUTE = "audio.frame"
CONTENT_TYPE = "application/octet-stream"


def _integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def sequence(value, minimum=0):
    return _integer(value) and minimum <= value <= MAX_SEQUENCE


def parse_headers(room, device, headers, pcm):
    if (not isinstance(headers, dict) or headers.get("room_id") != room or headers.get("device_id") != device
            or type(headers.get("schema_version")) is not int or headers["schema_version"] != 2):
        return None
    identifiers = ("message_id", "turn_id", "session_id", "timestamp_utc")
    for field in identifiers:
        value = headers.get(field)
        if not isinstance(value, str) or not 1 <= len(value) <= 128:
            return None
    try:
        if datetime.fromisoformat(headers["timestamp_utc"]).utcoffset() != timedelta(0):
            return None
    except ValueError:
        return None
    size = len(pcm)
    if not 0 < size <= FRAME_BYTES or size % 2:
        return None
    seq = headers.get("chunk_seq")
    if not sequence(seq) or not sequence(headers.get("token_version")):
        return None
    expected = {"sample_offset": seq * SAMPLES_PER_FRAME, "duration_ms": (size + 31) // 32,
                "sample_rate": 16000, "channels": 1, "format": "pcm_s16le", "final": size < FRAME_BYTES}
    for key, value in expected.items():
        field = headers.get(key)
        correct_type = _integer(field) if type(value) is int else type(field) is type(value)
        if not correct_type or field != value:
            return None
    # Pika decodes 64-bit AMQP fields as an int subclass. Normalize before persistence.
    keys = (*identifiers, "room_id", "device_id", "schema_version")
    return {**{key: headers[key] for key in keys}, **expected,
            "chunk_seq": int(seq), "token_version": int(headers["token_version"])}


def turn_receipt(state, turn_id):
    with state.conn.cursor(row_factory=dict_row) as cursor:
        turn = cursor.execute("SELECT * FROM speaking_turns WHERE room_id=%s AND turn_id=%s",
                              (state.room_id, turn_id)).fetchone()
    gaps = state.conn.execute(
        """SELECT first_seq,last_seq,disposition FROM capture_gaps
           WHERE turn_id=%s AND disposition IN ('PENDING','IRRECOVERABLE') ORDER BY first_seq""", (turn_id,),
    ).fetchall()
    state.notify(turn["device_id"], "TURN_RECEIPT", turn_id=turn_id, token_version=turn["token_version"],
                 last_attempted_chunk_seq=turn["last_attempted_seq"], cut_seq=turn["cut_seq"],
                 gaps=[(first, last) for first, last, status in gaps if status == "PENDING"],
                 irrecoverable_gaps=[(first, last) for first, last, status in gaps if status == "IRRECOVERABLE"],
                 capture_tail_unknown=turn["capture_tail_unknown"],
                 last_durably_admitted_contiguous_seq=turn["durable_through"])


def expire_replays(state):
    rows = state.conn.execute(
        """UPDATE speaking_turns SET replay_until=NULL
           WHERE room_id=%s AND replay_until <= %s RETURNING turn_id,device_id""",
        (state.room_id, state.now),
    ).fetchall()
    for turn_id, device in rows:
        state.conn.execute(
            """UPDATE capture_gaps SET disposition='IRRECOVERABLE'
               WHERE turn_id=%s AND disposition='PENDING'""", (turn_id,),
        )
        if device in state.members:
            turn_receipt(state, turn_id)


def _recover_gap(conn, turn_id, seq, gap):
    first, last, cause = gap
    conn.execute("DELETE FROM capture_gaps WHERE turn_id=%s AND first_seq=%s", (turn_id, first))
    ranges = [(first, seq - 1, "PENDING"), (seq, seq, "RECOVERED"), (seq + 1, last, "PENDING")]
    with conn.cursor() as cursor:
        cursor.executemany(
            """INSERT INTO capture_gaps (turn_id,first_seq,last_seq,cause,disposition)
               VALUES (%s,%s,%s,%s,%s)""",
            [(turn_id, start, end, cause, disposition) for start, end, disposition in ranges if start <= end],
        )


def admit(state, device, headers, pcm):
    conn = state.conn
    turn_id, seq = headers["turn_id"], headers["chunk_seq"]
    with conn.cursor(row_factory=dict_row) as cursor:
        turn = cursor.execute("SELECT * FROM speaking_turns WHERE room_id=%s AND turn_id=%s",
                              (state.room_id, turn_id)).fetchone()
    if (device not in state.members or not turn or turn["device_id"] != device
            or turn["session_id"] != headers["session_id"] or turn["token_version"] != headers["token_version"]):
        return "REJECTED"

    through = turn["durable_through"] if turn["durable_through"] is not None else -1
    checksum = sha256(pcm).hexdigest()
    previous = conn.execute(
        "SELECT sha256 FROM audio_frames WHERE turn_id=%s AND chunk_seq=%s", (turn_id, seq),
    ).fetchone()
    if previous:
        if previous[0] != checksum:
            return "REJECTED"
        _admission_receipt(state, device, headers, "ALREADY_ADMITTED", through)
        return "ALREADY_ADMITTED"

    gap = None
    final = headers["final"]
    if turn["phase"] == "REVOKING":
        return "DEFERRED"
    if turn["phase"] == "DRAINING" and turn["replay_until"] and turn["replay_until"] > state.now:
        if seq > turn["cut_seq"] or (final and seq != turn["cut_seq"]):
            return "REJECTED"
        gap = conn.execute(
            """SELECT first_seq,last_seq,cause FROM capture_gaps
               WHERE turn_id=%s AND disposition='PENDING' AND first_seq <= %s AND last_seq >= %s""",
            (turn_id, seq, seq),
        ).fetchone()
        if not gap:
            return "REJECTED"
    elif (turn["phase"] != "CURRENT" or state.room["state"] != "ACTIVE"
          or state.room["current_turn_id"] != turn_id or turn["lease_deadline"] <= state.now):
        return "REJECTED"
    elif final:
        return "DEFERRED"

    state.tx.save_frame(turn_id, seq, headers["sample_offset"], pcm)
    if gap:
        _recover_gap(conn, turn_id, seq, gap)
    if seq == through + 1:
        for (admitted_seq,) in conn.execute(
            "SELECT chunk_seq FROM audio_frames WHERE turn_id=%s AND chunk_seq > %s ORDER BY chunk_seq",
            (turn_id, through),
        ):
            if admitted_seq != through + 1:
                break
            through = admitted_seq
        conn.execute("UPDATE speaking_turns SET durable_through=%s WHERE turn_id=%s", (through, turn_id))
    event_id = uuid4().hex
    state.tx.enqueue(event_id, EXCHANGE, ROUTE, {
        **headers, "message_id": event_id, "correlation_id": headers["message_id"],
        "sha256": checksum,
    }, audio_frame=(turn_id, seq))
    _admission_receipt(state, device, headers, "ADMITTED", through)
    return "ADMITTED"


def _admission_receipt(state, device, headers, status, through):
    state.notify(device, "AUDIO_ADMISSION", correlation_id=headers["message_id"], status=status,
                 turn_id=headers["turn_id"], token_version=headers["token_version"], chunk_seq=headers["chunk_seq"],
                 last_durably_admitted_contiguous_seq=through)
