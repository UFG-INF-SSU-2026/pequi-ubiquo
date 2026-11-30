from datetime import datetime, timedelta
from uuid import uuid4

from .rules import activated, classify, resolve


REQUEST_EXCHANGE = "tower.intent.ex"
REQUEST_ROUTE = "intent.classify"
RESULT_EXCHANGE = "tower.intent.results.ex"
RESULT_ROUTE = "intent.detected"
REQUEST_AGE = timedelta(seconds=8)
PROMPT_AGE = timedelta(seconds=20)


def _current(state, turn_id=None, version=None, device=None):
    turn = state.turn
    return (state.room["state"] == "ACTIVE" and turn and turn["phase"] == "CURRENT"
            and turn["lease_deadline"] > state.now and state.eligible(turn["device_id"])
            and (turn_id is None or turn["turn_id"] == turn_id)
            and (version is None or turn["token_version"] == version)
            and (device is None or turn["device_id"] == device))


def collect(state):
    if not _current(state):
        return
    turn = state.turn
    row = state.conn.execute(
        """SELECT voice_processed,voice_boundary,voice_boundary_at
           FROM stt_progress WHERE turn_id=%s AND voice_boundary > voice_processed""", (turn["turn_id"],),
    ).fetchone()
    if not row:
        return
    start, end, observed = row
    state.conn.execute("UPDATE stt_progress SET voice_processed=%s WHERE turn_id=%s", (end, turn["turn_id"]))
    if observed is None or state.now - observed > REQUEST_AGE:
        return
    segments = state.conn.execute(
        """SELECT segment_id,text_final FROM transcript_segments WHERE turn_id=%s
           AND end_offset > %s AND end_offset <= %s ORDER BY start_offset,final_sequence LIMIT 41""",
        (turn["turn_id"], start, end),
    ).fetchall()
    text = " ".join(text for _, text in segments)
    if not text or len(segments) > 40 or len(text) > 800 or not activated(text):
        return
    identifier = uuid4().hex
    data = {
        "schema_version": 2, "message_id": identifier, "room_id": state.room_id,
        "device_id": turn["device_id"], "turn_id": turn["turn_id"], "token_version": turn["token_version"],
        "room_version": state.room["room_version"], "timestamp_utc": observed.isoformat(),
        "expires_at": (observed + REQUEST_AGE).isoformat(), "text": text,
        "evidence_segment_ids": [key for key, _ in segments],
    }
    state.tx.enqueue(identifier, REQUEST_EXCHANGE, REQUEST_ROUTE, data)


def _action(state, action, target=None):
    turn = state.turn
    message = {"action": action, "expected_room_version": state.room["room_version"],
               "expected_turn_id": turn["turn_id"], "expected_token_version": turn["token_version"]}
    if target is not None:
        message["target_device_id"] = target
    return state.command(turn["device_id"], message, voice_confirmed=action == "END")


def _note(state, device, reason):
    state.notify(device, "VOICE_FEEDBACK", reason=reason, turn_id=state.turn["turn_id"],
                 token_version=state.turn["token_version"])


def _prompt(state, device, action, candidates=()):
    turn_id = state.turn["turn_id"]
    identifier = uuid4().hex
    expires_at = state.now + PROMPT_AGE
    state.conn.execute("UPDATE voice_prompts SET resolved=true WHERE turn_id=%s AND NOT resolved", (turn_id,))
    state.conn.execute(
        """INSERT INTO voice_prompts (prompt_id,turn_id,room_version,expires_at,action,candidates)
           VALUES (%s,%s,%s,%s,%s,%s)""",
        (identifier, turn_id, state.room["room_version"], expires_at, action,
         [candidate["device_id"] for candidate in candidates]),
    )
    state.notify(device, "VOICE_PROMPT", turn_id=turn_id, token_version=state.turn["token_version"],
                 clarification_id=identifier, reason="AMBIGUOUS" if action == "HANDOFF" else action,
                 candidates=list(candidates), expires_at=expires_at.isoformat())


def accept_result(state, data):
    row = state.conn.execute(
        "SELECT payload FROM outbox WHERE room_id=%s AND event_id=%s AND exchange=%s",
        (state.room_id, data["correlation_id"], REQUEST_EXCHANGE),
    ).fetchone()
    if not row:
        return "INVALID"
    request = row[0]
    expected = ("device_id", "turn_id", "token_version", "room_version", "evidence_segment_ids")
    if any(data.get(key) != request[key] for key in expected):
        return "INVALID"
    if (request["room_version"] != state.room["room_version"]
            or not _current(state, request["turn_id"], request["token_version"], request["device_id"])
            or state.now > datetime.fromisoformat(request["expires_at"])):
        return "STALE_STATE"
    action, name = data.get("intent"), data.get("mentioned_name", "")
    if action == "NONE":
        return "ACCEPTED"
    # Recheck named evidence as well as role: the classifier cannot invent an action or a target.
    if not isinstance(name, str) or classify(request["text"], lambda command: (action, name)) != (action, name):
        return "INVALID"
    device = request["device_id"]
    coordinator = state.is_coordinator(device)
    if action == "END" and coordinator or action == "RELEASE_TURN" and not coordinator:
        _prompt(state, device, action)
    elif action == "RETURN_TO_COORDINATOR" and not coordinator:
        return _action(state, "RELEASE_TURN")
    elif action == "HANDOFF":
        return _resolve_handoff(state, device, name)
    return "ACCEPTED"


def _resolve_handoff(state, device, name):
    rows = state.conn.execute(
        """SELECT p.participant_id,d.device_id,p.given_name,p.family_name,p.full_name
           FROM participants p JOIN devices d USING (room_id,participant_id)
           WHERE p.room_id=%s ORDER BY p.full_name,d.device_id""", (state.room_id,),
    ).fetchall()
    by_person = {}
    for participant, key, given, family, label in rows:
        if participant not in by_person or state.eligible(key):
            by_person[participant] = (key, given, family, label)
    profiles = {key: (given, family, label) for key, given, family, label in by_person.values()}
    status, matches = resolve(name, [(key, given, family) for key, (given, family, _) in profiles.items()])
    if status == "AMBIGUOUS":
        _prompt(state, device, "HANDOFF", [
            {"device_id": key, "name": profiles[key][2], "available": key != device and state.eligible(key)}
            for key in matches
        ])
    elif status == "UNIQUE":
        target = matches[0]
        if target != device and state.eligible(target):
            return _action(state, "HANDOFF", target)
        _note(state, device, "UNAVAILABLE")
    else:
        _note(state, device, status)
    return "ACCEPTED"


def reply(state, device, message):
    identifier = message.get("clarification_id")
    turn_id = message.get("expected_turn_id")
    token = message.get("expected_token_version")
    if (not isinstance(identifier, str) or not isinstance(turn_id, str) or type(token) is not int
            or not _current(state, turn_id, token, device)):
        return "STALE_STATE"
    row = state.conn.execute(
        """SELECT action,candidates FROM voice_prompts WHERE prompt_id=%s AND turn_id=%s AND room_version=%s
           AND expires_at > %s AND NOT resolved""",
        (identifier, turn_id, state.room["room_version"], state.now),
    ).fetchone()
    if row is None:
        return "STALE_STATE"
    action, allowed = row
    if message["action"] == "CANCEL_VOICE":
        state.conn.execute("UPDATE voice_prompts SET resolved=true WHERE prompt_id=%s", (identifier,))
        return "ACCEPTED"
    target = message.get("target_device_id")
    if action == "HANDOFF" and (target not in allowed or target == device or not state.eligible(target)):
        return "TARGET_UNAVAILABLE"
    if action != "HANDOFF" and target is not None:
        return "REJECTED"
    result = _action(state, action, target)
    if result == "ACCEPTED":
        state.conn.execute("UPDATE voice_prompts SET resolved=true WHERE prompt_id=%s", (identifier,))
    return result
