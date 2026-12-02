from datetime import timedelta
from uuid import uuid4

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from tower_control.multichannel import DRAIN


BUILD_EXCHANGE = "tower.minutes.ex"
BUILD_ROUTE = "minutes.build"
RESULT_EXCHANGE = "tower.minutes.results.ex"
RESULT_ROUTES = {"minutes.completed": "READY", "minutes.failed": "FAILED"}
RETRY_ACTION = "RETRY_MINUTES"
PARTIAL_ACTION = "AUTHORIZE_PARTIAL_MINUTES"
VERSION = 1
WAIT_ALERT = timedelta(seconds=12)


def job(conn, room):
    with conn.cursor(row_factory=dict_row) as cursor:
        return cursor.execute("SELECT * FROM room_finalizations WHERE room_id=%s", (room,)).fetchone()


def start(state, device, *, verbal, timed=False):
    reason = "TIMER" if timed else "VERBAL_COMMAND_CONFIRMED" if verbal else "MANUAL"
    state.conn.execute(
        """INSERT INTO room_finalizations (room_id,requested_at,ended_by,requested_device_id,stage)
           VALUES (%s,%s,%s,%s,'DRAINING') ON CONFLICT (room_id) DO NOTHING""",
        (state.room_id, state.now, reason, device),
    )
    state.conn.execute("UPDATE rooms SET ended_at=COALESCE(ended_at,%s) WHERE room_id=%s",
                       (state.now, state.room_id))
    emit_status(state)


def _turns(conn, room):
    with conn.cursor(row_factory=dict_row) as cursor:
        return cursor.execute(
            """SELECT t.turn_id,t.token_version,t.phase,t.cut_seq,t.durable_through,
                      t.capture_tail_unknown,t.created_at,s.drain_received_at
               FROM speaking_turns t LEFT JOIN stt_progress s USING (turn_id)
               WHERE t.room_id=%s ORDER BY t.token_version""", (room,),
        ).fetchall()


def _losses(conn, room, turns):
    gaps = [
        {"turn": token, "first_seq": first, "last_seq": last, "cause": cause}
        for token, first, last, cause in conn.execute(
            """SELECT t.token_version,g.first_seq,g.last_seq,g.cause FROM capture_gaps g
               JOIN speaking_turns t USING (turn_id) WHERE t.room_id=%s
               AND g.disposition IN ('IRRECOVERABLE','ACCEPTED') ORDER BY t.token_version,g.first_seq""", (room,),
        )
    ]
    gaps.extend({"turn": turn["token_version"], "cause": "UNKNOWN_TAIL"} for turn in turns if turn["capture_tail_unknown"])
    return gaps


def _barrier(state):
    if state.turn is not None:
        return None
    turns = _turns(state.conn, state.room_id)
    if any(not (turn["phase"] == "CLOSED" and turn["cut_seq"] == -1 and not turn["capture_tail_unknown"])
           and not (turn["phase"] == "DRAINING" and turn["cut_seq"] is not None and turn["drain_received_at"])
           for turn in turns):
        return None
    if state.conn.execute(
        """SELECT 1 FROM capture_gaps JOIN speaking_turns USING (turn_id)
           WHERE room_id=%s AND disposition='PENDING' LIMIT 1""", (state.room_id,),
    ).fetchone():
        return None
    return turns, _losses(state.conn, state.room_id, turns)


def advance(state):
    if state.room["state"] != "FINALIZING":
        return
    current = job(state.conn, state.room_id)
    if not current or current["stage"] != "DRAINING":
        return
    if state.multichannel:
        if state.now >= current["requested_at"] + DRAIN:
            _freeze(state, current, [], [])
        return
    barrier = _barrier(state)
    if barrier is None:
        if current["error_code"] is None and state.now - current["requested_at"] >= WAIT_ALERT:
            state.conn.execute("UPDATE room_finalizations SET error_code='DRAIN_WAIT' WHERE room_id=%s", (state.room_id,))
            emit_status(state)
        return
    turns, losses = barrier
    if losses:
        state.conn.execute("UPDATE room_finalizations SET stage='LOSS',error_code='CAPTURE_LOSS' WHERE room_id=%s",
                           (state.room_id,))
        state.transition("FINALIZATION_FAILED")
        state.broadcast()
        emit_status(state)
    else:
        _freeze(state, current, turns, losses)


def act(state, device, action):
    if state.room["state"] != "FINALIZATION_FAILED" or not state.is_coordinator(device):
        return "REJECTED"
    current = job(state.conn, state.room_id)
    if not current:
        return "REJECTED"
    if action == PARTIAL_ACTION and current["stage"] == "LOSS":
        barrier = _barrier(state)
        if barrier is None:
            return "STALE_STATE"
        turns, losses = barrier
        if not losses:
            return "STALE_STATE"
        state.conn.execute(
            """UPDATE capture_gaps g SET disposition='ACCEPTED' FROM speaking_turns t
               WHERE g.turn_id=t.turn_id AND t.room_id=%s AND g.disposition='IRRECOVERABLE'""", (state.room_id,),
        )
        _freeze(state, current, turns, losses, authorized_by=device)
        return "ACCEPTED"
    if action == RETRY_ACTION and current["stage"] == "FAILED":
        _dispatch(state, current["snapshot_id"])
        return "ACCEPTED"
    return "REJECTED"


def _freeze(state, current, turns, losses, *, authorized_by=None):
    conn, room = state.conn, state.room_id
    snapshot = uuid4().hex
    names = conn.execute(
        """SELECT p.participant_id,p.full_name FROM participants p WHERE p.room_id=%s
           AND (p.participant_id=%s OR EXISTS (
             SELECT 1 FROM devices d JOIN room_presence pr USING (room_id,device_id)
             WHERE d.room_id=p.room_id AND d.participant_id=p.participant_id
           )) ORDER BY p.full_name,p.participant_id""",
        (room, state.room["coordinator_participant_id"]),
    ).fetchall()
    label = conn.execute("SELECT title FROM room_ingress WHERE room_id=%s", (room,)).fetchone()
    size = conn.execute(
        """SELECT COALESCE(sum(f.byte_size),0) FROM audio_frames f JOIN speaking_turns t USING (turn_id)
           WHERE t.room_id=%s""", (room,),
    ).fetchone()[0]
    started = turns[0]["created_at"] if turns else state.room["created_at"]
    if state.multichannel:
        started = conn.execute("SELECT min(started_at) FROM capture_periods WHERE room_id=%s", (room,)).fetchone()[0] or started
    metadata = {
        "room_id": room, "title": label[0] if label and label[0] else "Ata da reunião",
        "started_at": min(started, current["requested_at"]).isoformat(),
        "ended_at": current["requested_at"].isoformat(), "ended_by": current["ended_by"],
        "coordinator": dict(names)[state.room["coordinator_participant_id"]] or "Aparelho responsável",
        "participants": [name for _, name in names if name], "net_audio_ms": size // 32, "losses": losses,
        "turns": [{"turn_id": turn["turn_id"], "last_chunk_seq": turn["cut_seq"]} for turn in turns],
    }
    if state.multichannel:
        metadata.update(multichannel=True, coordinator="Aparelho responsável", participants=[])
    if authorized_by:
        metadata["partial_authorization"] = {"device_id": authorized_by, "timestamp_utc": state.now.isoformat()}
    conn.execute("INSERT INTO transcript_snapshots (snapshot_id,room_id,complete,metadata) VALUES (%s,%s,%s,%s)",
                 (snapshot, room, not losses, Jsonb(metadata)))
    conn.execute(
        """INSERT INTO snapshot_segments (room_id,snapshot_id,position,turn_id,segment_id,speaker_name)
           SELECT %s,%s,(row_number() OVER (ORDER BY t.token_version,f.start_offset,f.final_sequence)-1)::int,
                  f.turn_id,f.segment_id,COALESCE(p.full_name, 'Captação')
           FROM transcript_segments f JOIN speaking_turns t USING (turn_id)
           JOIN devices d ON (d.room_id,d.device_id)=(t.room_id,t.device_id)
           JOIN participants p ON (p.room_id,p.participant_id)=(d.room_id,d.participant_id)
           WHERE t.room_id=%s""",
        (room, snapshot, room),
    )
    conn.execute(
        "INSERT INTO minutes_versions (snapshot_id,version,status,complete) VALUES (%s,%s,'PENDING',%s)",
        (snapshot, VERSION, not losses),
    )
    conn.execute("UPDATE speaking_turns SET phase='CLOSED',replay_until=NULL WHERE room_id=%s AND phase='DRAINING'",
                 (room,))
    _dispatch(state, snapshot)


def _dispatch(state, snapshot):
    conn, room = state.conn, state.room_id
    identifier = uuid4().hex
    complete, data = conn.execute("SELECT complete,metadata FROM transcript_snapshots WHERE snapshot_id=%s",
                                  (snapshot,)).fetchone()
    conn.execute("UPDATE minutes_versions SET status='PENDING' WHERE snapshot_id=%s AND version=%s",
                 (snapshot, VERSION))
    conn.execute(
        """UPDATE room_finalizations SET snapshot_id=%s,job_id=%s,stage='BUILDING',error_code=NULL WHERE room_id=%s""",
        (snapshot, identifier, room),
    )
    state.tx.enqueue(identifier, BUILD_EXCHANGE, BUILD_ROUTE,
                     {"schema_version": 2, "message_id": identifier, "job_id": identifier, "room_id": room,
                      "snapshot_id": snapshot, "version": VERSION, "expected_turns": data["turns"],
                      "completeness": "COMPLETE" if complete else "PARTIAL", "ended_by": data["ended_by"],
                      "timestamp_utc": state.now.isoformat()})
    state.transition("FINALIZING")
    state.broadcast()
    emit_status(state)


def emit_status(state, device=None):
    current = job(state.conn, state.room_id)
    if not current:
        return
    stage = current["stage"]
    for key in [device] if device is not None else state.members:
        admin = state.is_coordinator(key)
        if stage in {"LOSS", "FAILED"} and not admin:
            continue
        fields = {"status": stage}
        if admin:
            fields["reason"] = current["error_code"]
            if stage == "LOSS":
                fields["losses"] = _losses(state.conn, state.room_id, _turns(state.conn, state.room_id))
        if stage == "READY":
            fields["complete"] = state.conn.execute("SELECT complete FROM rooms WHERE room_id=%s",
                                                     (state.room_id,)).fetchone()[0]
        state.notify(key, "MINUTES_STATUS", **fields)


def result(state, route, data):
    current = job(state.conn, state.room_id)
    if (not current or current["stage"] != "BUILDING" or current["job_id"] != data.get("job_id")
            or current["snapshot_id"] != data.get("snapshot_id") or data.get("version") != VERSION):
        return "STALE_STATE"
    status = RESULT_ROUTES[route]
    canonical = state.conn.execute(
        """SELECT payload FROM outbox WHERE room_id=%s AND event_id=%s AND exchange=%s AND routing_key=%s""",
        (state.room_id, data["message_id"], RESULT_EXCHANGE, route),
    ).fetchone()
    if canonical != (data,) or data.get("status") != status:
        return "INVALID"
    version = state.conn.execute(
        """SELECT m.status,m.complete,p.sha256 FROM minutes_versions m LEFT JOIN pdf_artifacts p USING (snapshot_id,version)
           WHERE m.snapshot_id=%s AND m.version=%s""", (current["snapshot_id"], VERSION),
    ).fetchone()
    if not version or version[0] != status or (status == "READY" and not version[2]):
        return "INVALID"
    state.conn.execute("UPDATE room_finalizations SET stage=%s,error_code=%s WHERE room_id=%s",
                       (status, data.get("code"), state.room_id))
    if status == "READY":
        state.conn.execute("UPDATE rooms SET complete=%s WHERE room_id=%s", (version[1], state.room_id))
        state.conn.execute("UPDATE room_ingress SET join_expires_at=LEAST(join_expires_at,%s) WHERE room_id=%s",
                           (state.now, state.room_id))
    state.transition("CLOSED" if status == "READY" else "FINALIZATION_FAILED")
    state.broadcast()
    emit_status(state)
    return "ACCEPTED"
