from datetime import datetime, timedelta, timezone
from uuid import uuid4

from psycopg.rows import dict_row
from tower_persistence.store import RoomTransaction
from tower_stt.storage import final_page
from tower_intent import commands as voice
from tower_minutes import finalize

from . import audio, multichannel, sensing
from .selection import Reading, SelectionPolicy, SourceSelection


LEASE_MS = 6000
PASSIVE_LEASE_MS = 4500
PRESENCE_MAX_AGE = timedelta(seconds=5)
ADMIN_ACTIONS = {"START", "PAUSE", "RESUME", "END", "RECLAIM_TOKEN", finalize.RETRY_ACTION, finalize.PARTIAL_ACTION}
ROUTES = {"room.command", "device.ack", "device.heartbeat"}


def durable_receipt(sequences, last_attempted):
    """Return the durable contiguous prefix and the missing ranges through the cut."""
    next_expected = 0
    missing = []
    for sequence in sequences:
        if sequence > next_expected:
            missing.append((next_expected, sequence - 1))
        next_expected = sequence + 1
    if next_expected <= last_attempted:
        missing.append((next_expected, last_attempted))
    return missing[0][0] - 1 if missing else last_attempted, missing


class RoomControl:
    def __init__(self, store, clock=lambda: datetime.now(timezone.utc), selection_policy=SelectionPolicy()):
        self.store = store
        self.clock = clock
        self.monitors = {}
        self.selection_policy = selection_policy
        self.selectors = {}

    def _connect(self):
        return self.store.connection()

    def snapshot(self, room_id):
        with self._connect() as conn:
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            return RoomState(conn, room_id, self.clock()).snapshot()

    def receive(self, room_id, device, route, message):
        identifier = message.get("message_id")
        identity = message.get("actor_id", device) if route == "room.command" else message.get("device_id", device)
        if (route not in ROUTES or not isinstance(identifier, str) or not 1 <= len(identifier) <= 128
                or message.get("schema_version") != 2 or message.get("room_id") != room_id or identity != device):
            return "INVALID"

        def apply(tx):
            session = RoomState(tx.conn, room_id, self.clock(), tx)
            actor = session.members.get(device)
            if actor is None:
                return "REJECTED"
            if route == "device.heartbeat":
                return session.heartbeat(device, message)
            if route == "device.ack":
                return session.acknowledge(device, message)
            if message.get("action") == "GET_TRANSCRIPT":
                after = message.get("after_final_sequence", 0)
                if type(after) is not int or not 0 <= after < 2**63:
                    return "INVALID"
                items, more = final_page(tx.conn, room_id, after)
                session.notify(device, "TRANSCRIPT_HISTORY", after_final_sequence=after,
                               segments=items, more=more, correlation_id=identifier)
                return "ACCEPTED"
            result = session.command(device, message)
            session.notify(device, "room.command.result", correlation_id=identifier,
                           status=result, current_room_version=session.room["room_version"])
            if message.get("action") == "GET_STATE" or result != "ACCEPTED":
                session.notify(device, "ROOM_STATE", snapshot=session.snapshot())
            if message.get("action") == "GET_STATE":
                finalize.emit_status(session, device)
                for (turn_id,) in tx.conn.execute(
                    """SELECT turn_id FROM speaking_turns
                       WHERE room_id=%s AND device_id=%s AND cut_seq IS NOT NULL
                       ORDER BY token_version DESC LIMIT 16""", (room_id, device),
                ):
                    audio.turn_receipt(session, turn_id)
            return result

        accepted, result = self.store.apply_once(room_id, f"turn:{room_id}:{device}", identifier, apply)
        return result if accepted else "DUPLICATE"

    def receive_audio(self, room_id, device, headers, pcm):
        if headers.get("schema_version") == 4:
            return multichannel.receive(self, room_id, device, headers, pcm)
        parsed = audio.parse_headers(room_id, device, headers, pcm)
        if parsed is None:
            return "INVALID"
        with self._connect() as conn:
            conn.execute("SELECT 1 FROM rooms WHERE room_id=%s FOR UPDATE", (room_id,))
            state = RoomState(conn, room_id, self.clock(), RoomTransaction(conn, room_id))
            result = audio.admit(state, device, parsed, pcm)
            active = (result == "ADMITTED" and state.turn and state.turn["phase"] == "CURRENT"
                      and state.turn["turn_id"] == parsed["turn_id"])
        if active:
            self._monitor(room_id).active(parsed["turn_id"], parsed["chunk_seq"], sensing.pcm_dbfs(pcm), state.now)
        return result

    def _monitor(self, room_id):
        if room_id not in self.monitors:
            self.monitors[room_id] = sensing.Monitor()
        return self.monitors[room_id]

    def receive_ambient(self, room_id, device, payload):
        now = self.clock()
        reading = sensing.parse_ambient(room_id, device, payload, now)
        if reading is None:
            return False
        with self._connect() as conn:
            state = RoomState(conn, room_id, now)
            member = state.members.get(device)
            if reading["schema_version"] == 3:
                active = state.turn and state.turn["device_id"] == device and state.turn["phase"] == "CURRENT"
                if (not state.sensor or state.room["state"] != "ACTIVE" or not state.eligible(device)
                        or member["session_id"] != reading["session_id"]
                        or state.room["room_version"] != reading["room_version"]
                        or (reading["sensor_mode"] == "ACTIVE_CAPTURE") != bool(active)):
                    return False
                return self._selector(room_id).record(device, Reading.from_payload(reading, now))
            if (state.sensor or not state.passive_allowed(device) or not member or member["session_id"] != reading["session_id"]
                    or state.room["room_version"] != reading["room_version"]):
                return False
        self._monitor(room_id).passive(device, reading["session_id"], reading["rms_dbfs"],
                                       reading["voice_activity_detected"],
                                       min(now, datetime.fromisoformat(reading["timestamp_utc"])), reading["sample_seq"],
                                       reading["room_version"])
        return True

    def _selector(self, room_id):
        if room_id not in self.selectors:
            self.selectors[room_id] = SourceSelection(self.selection_policy)
        return self.selectors[room_id]

    def receive_intent(self, room_id, message):
        identifier = message.get("message_id")
        correlation = message.get("correlation_id")
        if (message.get("room_id") != room_id or message.get("schema_version") != 2
                or not isinstance(correlation, str) or not 1 <= len(correlation) <= 96
                or identifier != f"{correlation}:result"):
            return "INVALID"
        def apply(tx):
            state = RoomState(tx.conn, room_id, self.clock(), tx)
            return "REJECTED" if state.sensor else voice.accept_result(state, message)

        accepted, result = self.store.apply_once(room_id, "voice", identifier, apply)
        return result if accepted else "DUPLICATE"

    def receive_minutes(self, room_id, route, message):
        identifier = message.get("message_id")
        if (route not in finalize.RESULT_ROUTES or message.get("room_id") != room_id or message.get("schema_version") != 2
                or not isinstance(identifier, str) or not 1 <= len(identifier) <= 128):
            return "INVALID"
        accepted, outcome = self.store.apply_once(
            room_id, "minutes-result", identifier,
            lambda tx: finalize.result(RoomState(tx.conn, room_id, self.clock(), tx), route, message),
        )
        return outcome if accepted else "DUPLICATE"

    def tick(self, room_id):
        """Expired leases trigger a revocation. They never authorize a replacement."""
        with self._connect() as conn:
            conn.execute("SELECT 1 FROM rooms WHERE room_id=%s FOR UPDATE", (room_id,))
            state = RoomState(conn, room_id, self.clock(), RoomTransaction(conn, room_id))
            audio.expire_replays(state)
            state.expire_meeting()
            if (state.turn and state.turn["phase"] in {"CURRENT", "OFFERED"}
                    and state.turn["lease_deadline"] <= state.now):
                state.begin_revoke(None)
                state.broadcast()
            if state.sensor and not state.multichannel:
                self._select_source(state)
            elif not state.sensor:
                voice.collect(state)
            finalize.advance(state)
            monitors = {key: member["session_id"] for key, member in state.members.items()
                        if state.passive_allowed(key)}
            current = state.turn["turn_id"] if state.turn and state.turn["phase"] == "CURRENT" else None
            phase = state.room["state"]
            condition, count = self._monitor(room_id).condition(
                phase, current, monitors, state.now, state.room["room_version"],
            )
            if phase == "ACTIVE" and state.turn and not current:
                condition = "UNKNOWN"
            coordinator = next((key for key, member in state.members.items()
                                if state.is_coordinator(key) and member["seen_at"] is not None
                                and member["seen_at"] >= state.now - PRESENCE_MAX_AGE), None)
            return coordinator, condition, count, current, state.room["room_version"], state.now

    def _select_source(self, state):
        room_id = state.room_id
        turn = state.turn
        if (turn and turn["phase"] == "REVOKING"
                and state.now >= turn["lease_deadline"] + timedelta(seconds=1)):
            state.finish_revoke(turn["last_reported_seq"], turn["last_reported_seq"], False)
            state.broadcast()
            turn = state.turn
        if state.room["state"] != "ACTIVE":
            self.selectors.pop(room_id, None)
            return
        if turn and turn["phase"] != "CURRENT":
            return
        available = {key: member["session_id"] for key, member in state.members.items() if state.eligible(key)}
        current = turn["device_id"] if turn else None
        if current and current not in available:
            state.begin_revoke(None)
            state.broadcast()
            return
        target = self._selector(room_id).choose(current, available, state.room["room_version"], state.now,
                                                state.sensor["last_source_change_at"])
        if target:
            if turn:
                state.begin_revoke(target)
            else:
                state.grant(target)
            state.broadcast()

    def recover(self, room_id):
        def apply(tx):
            state = RoomState(tx.conn, room_id, self.clock(), tx)
            if state.room["state"] in {"ACTIVE", "RECOVERING"}:
                state.begin_revoke(None, "RECOVERING" if state.turn else "PAUSED", repeat=True)
                state.broadcast()
        self.store.apply_once(room_id, "turn:recovery", uuid4().hex, apply)


class RoomState:
    def __init__(self, conn, room_id, now, tx=None):
        self.conn = conn
        self.room_id = room_id
        self.now = now
        self.tx = tx
        with conn.cursor(row_factory=dict_row) as cursor:
            self.room = cursor.execute("SELECT * FROM rooms WHERE room_id=%s", (room_id,)).fetchone()
            self.sensor = cursor.execute("SELECT * FROM sensor_rooms WHERE room_id=%s", (room_id,)).fetchone()
            self.turn = cursor.execute("SELECT * FROM speaking_turns WHERE turn_id=%s",
                                       (self.room["current_turn_id"],)).fetchone()
            people = cursor.execute(
                """SELECT d.device_id, p.full_name, p.participant_id, pr.session_id, pr.nonce, pr.available, pr.seen_at
                   FROM devices d JOIN participants p USING (room_id, participant_id)
                   LEFT JOIN room_presence pr USING (room_id, device_id)
                   LEFT JOIN ingress_enrollments e USING (room_id, device_id)
                   WHERE d.room_id=%s AND d.revoked_at IS NULL
                     AND (e.device_id IS NULL OR (e.broker_provisioned_at IS NOT NULL AND e.expires_at > %s))
                   ORDER BY p.full_name, d.device_id""", (room_id, now),
            ).fetchall()
        self.members = {person["device_id"]: person for person in people}
        self.multichannel = bool(self.sensor and self.sensor["multichannel"])

    def is_coordinator(self, device):
        if self.sensor:
            return device == self.sensor["host_device_id"]
        return self.members[device]["participant_id"] == self.room["coordinator_participant_id"]

    def eligible(self, device):
        member = self.members.get(device)
        return bool(member and member["available"] and member["seen_at"] >= self.now - PRESENCE_MAX_AGE)

    def passive_allowed(self, device):
        return (self.room["state"] == "ACTIVE" and self.eligible(device)
                and (self.turn is None or self.turn["device_id"] != device))

    def snapshot(self):
        names = ("device_id", "turn_id", "phase", "token_version", "grant_message_id", "revoke_message_id")
        return {
            "room_version": self.room["room_version"], "state": self.room["state"],
            **({"multichannel": True, "capture_block_samples": self.sensor["capture_block_samples"]}
               if self.multichannel else {}),
            "turn": {name: self.turn[name] for name in names} if self.turn else None,
            "members": [{"device_id": key, "name": member["full_name"] or "Aparelho", "available": self.eligible(key),
                         "role": "COORDINATOR" if self.is_coordinator(key) else "PARTICIPANT"}
                        for key, member in self.members.items()],
        }

    def transition(self, state=None, turn_id=None, pending=None):
        state = state or self.room["state"]
        if self.sensor and state != self.room["state"]:
            elapsed = self.active_time_ms()
            started = self.now if state == "ACTIVE" else None
            code = None if state == "FINALIZING" else self.sensor["join_code"]
            self.conn.execute(
                "UPDATE sensor_rooms SET active_elapsed_ms=%s, active_since=%s, join_code=%s WHERE room_id=%s",
                (elapsed, started, code, self.room_id),
            )
            self.sensor.update(active_elapsed_ms=elapsed, active_since=started, join_code=code)
        version = self.tx.transition(self.room["room_version"], state, turn_id)
        if self.multichannel and state != self.room["state"]:
            if self.room["state"] == "ACTIVE":
                self.conn.execute(
                    "UPDATE capture_periods SET ended_at=%s WHERE room_id=%s AND ended_at IS NULL",
                    (self.now, self.room_id),
                )
            if state == "ACTIVE":
                self.conn.execute(
                    "INSERT INTO capture_periods (room_id,version,started_at) VALUES (%s,%s,%s)",
                    (self.room_id, version, self.now),
                )
        pending_session = self.members[pending]["session_id"] if pending else None
        self.conn.execute("UPDATE rooms SET pending_device_id=%s, pending_session_id=%s WHERE room_id=%s",
                          (pending, pending_session, self.room_id))
        self.room.update(state=state, room_version=version, current_turn_id=turn_id,
                         pending_device_id=pending, pending_session_id=pending_session)

    def active_time_ms(self):
        start = self.sensor["active_since"]
        current = max(0, int((self.now - start).total_seconds() * 1000)) if start else 0
        return self.sensor["active_elapsed_ms"] + current

    def end(self, device, *, verbal=False, timed=False):
        self.begin_revoke(None, "FINALIZING")
        finalize.start(self, device, verbal=verbal, timed=timed)

    def expire_meeting(self):
        if self.sensor and self.room["state"] == "ACTIVE":
            duration = self.sensor["duration_seconds"]
            if duration is not None and self.active_time_ms() >= 1000 * duration:
                self.end(self.sensor["host_device_id"], timed=True)
                self.broadcast()

    def notify(self, device, command, event_id=None, **fields):
        event_id = event_id or uuid4().hex
        route = f"room.{self.room_id}.device.{device}"
        data = {"schema_version": 2, "message_id": event_id, "room_id": self.room_id,
                "timestamp_utc": self.now.isoformat(), "room_version": self.room["room_version"],
                "device_id": device, "command": command, **fields}
        self.tx.enqueue(event_id, "tower.control.ex", route, data)

    def broadcast(self):
        view = self.snapshot()
        for device in self.members:
            self.notify(device, "ROOM_STATE", snapshot=view)

    def grant(self, device, state=None):
        turn_id, grant_id = uuid4().hex, uuid4().hex
        token = self.conn.execute(
            "SELECT COALESCE(max(token_version),0)+1 FROM speaking_turns WHERE room_id=%s", (self.room_id,),
        ).fetchone()[0]
        deadline = self.now + timedelta(milliseconds=LEASE_MS)
        self.tx.create_turn(turn_id, device, token, deadline, "OFFERED")
        member = self.members[device]
        self.conn.execute("UPDATE speaking_turns SET session_id=%s, grant_message_id=%s WHERE turn_id=%s",
                          (member["session_id"], grant_id, turn_id))
        self.turn = dict(turn_id=turn_id, device_id=device, token_version=token, phase="OFFERED",
                         session_id=member["session_id"], grant_message_id=grant_id,
                         revoke_message_id=None, lease_deadline=deadline)
        self.transition(state, turn_id)
        if self.sensor:
            self.conn.execute("UPDATE sensor_rooms SET last_source_change_at=%s WHERE room_id=%s",
                              (self.now, self.room_id))
            self.sensor["last_source_change_at"] = self.now
        self.notify(device, "GRANT_TOKEN", grant_id, turn_id=turn_id, token_version=token,
                    lease_duration_ms=LEASE_MS, correlation_id=member["nonce"], session_id=member["session_id"])

    def begin_revoke(self, target, state=None, repeat=False):
        turn = self.turn
        if not turn:
            self.transition(state)
            return
        initial = turn["phase"] != "REVOKING"
        if initial:
            turn.update(phase="REVOKING", revoke_message_id=uuid4().hex)
            self.conn.execute("UPDATE speaking_turns SET phase='REVOKING', revoke_message_id=%s WHERE turn_id=%s",
                              (turn["revoke_message_id"], turn["turn_id"]))
        self.transition(state, turn["turn_id"], target)
        if initial or repeat:
            self.notify(turn["device_id"], "REVOKE_TOKEN", correlation_id=turn["revoke_message_id"],
                        turn_id=turn["turn_id"], token_version=turn["token_version"])

    def command(self, device, message, *, voice_confirmed=False):
        action = message.get("action")
        if action == "GET_STATE":
            return "ACCEPTED"
        if self.sensor and (voice_confirmed or not isinstance(action, str) or action not in {
            "START", "PAUSE", "RESUME", "END", finalize.RETRY_ACTION, finalize.PARTIAL_ACTION,
        }):
            return "REJECTED"
        version = message.get("expected_room_version")
        if type(version) is not int or version != self.room["room_version"]:
            return "STALE_STATE"
        if action in ("CONFIRM_VOICE", "CANCEL_VOICE"):
            return voice.reply(self, device, message)
        state, turn = self.room["state"], self.turn
        coordinator = self.is_coordinator(device)
        if not isinstance(action, str) or (action in ADMIN_ACTIONS and not coordinator):
            return "REJECTED"
        if action in (finalize.RETRY_ACTION, finalize.PARTIAL_ACTION):
            return finalize.act(self, device, action)
        if (action, state) in {("START", "WAITING"), ("RESUME", "PAUSED")} and not turn:
            if not self.eligible(device):
                return "TARGET_UNAVAILABLE"
            if not self.sensor and action == "RESUME" and self.conn.execute(
                """SELECT 1 FROM speaking_turns t WHERE t.room_id=%s AND
                     (t.capture_tail_unknown OR EXISTS (
                       SELECT 1 FROM capture_gaps g WHERE g.turn_id=t.turn_id
                         AND g.disposition IN ('PENDING','IRRECOVERABLE')
                     )) LIMIT 1""", (self.room_id,),
            ).fetchone():
                return "REJECTED"
            if self.multichannel:
                self.transition("ACTIVE")
            else:
                self.grant(device, "ACTIVE")
        elif action == "PAUSE" and state == "ACTIVE":
            self.begin_revoke(None, "PAUSED")
        elif action == "END" and state in {"WAITING", "ACTIVE", "PAUSED", "RECOVERING"}:
            self.end(device, verbal=voice_confirmed)
        elif action in {"HANDOFF", "RECLAIM_TOKEN", "RELEASE_TURN"} and state == "ACTIVE":
            return self.transfer(device, coordinator, action, message)
        else:
            return "REJECTED"
        self.broadcast()
        return "ACCEPTED"

    def transfer(self, device, coordinator, action, message):
        turn = self.turn
        if turn and turn["phase"] != "CURRENT":
            return "STALE_STATE"
        if action == "RELEASE_TURN" and (coordinator or "target_device_id" in message):
            return "REJECTED"
        if not coordinator:
            if not turn or turn["device_id"] != device:
                return "REJECTED"
            if (message.get("expected_turn_id") != turn["turn_id"]
                    or message.get("expected_token_version") != turn["token_version"]):
                return "STALE_STATE"
        target = device
        if action == "HANDOFF":
            target = message.get("target_device_id")
        elif action == "RELEASE_TURN":
            target = next((key for key in self.members if self.is_coordinator(key) and self.eligible(key)), None)
        if action != "RELEASE_TURN" and (not isinstance(target, str) or not self.eligible(target)):
            return "TARGET_UNAVAILABLE"
        if turn and target == turn["device_id"]:
            return "REJECTED"
        if turn:
            self.begin_revoke(target)
        else:
            self.grant(target)
        self.broadcast()
        return "ACCEPTED"

    def acknowledge(self, device, message):
        turn = self.turn
        if (not turn or turn["device_id"] != device or message.get("turn_id") != turn["turn_id"]
                or type(message.get("token_version")) is not int
                or message.get("token_version") != turn["token_version"]):
            return "REJECTED"
        ack = message.get("ack")
        correlation = message.get("correlation_id")
        if ack == "ACK_ACTIVE" and turn["phase"] == "OFFERED" and correlation == turn["grant_message_id"]:
            if self.room["state"] != "ACTIVE" or self.now >= turn["lease_deadline"]:
                return "STALE_STATE"
            self.conn.execute("UPDATE speaking_turns SET phase='CURRENT' WHERE turn_id=%s", (turn["turn_id"],))
            turn["phase"] = "CURRENT"
            self.transition(turn_id=turn["turn_id"])
        elif ack == "ACK_REVOKED" and turn["phase"] == "REVOKING" and correlation == turn["revoke_message_id"]:
            attempted = message.get("last_attempted_chunk_seq", -1)
            if not self.finish_revoke(attempted, message.get("last_produced_chunk_seq", attempted),
                                      message.get("capture_history_available", True)):
                return "REJECTED"
        else:
            return "REJECTED"
        self.broadcast()
        return "ACCEPTED"

    def finish_revoke(self, attempted, produced, history):
        turn = self.turn
        if (not audio.sequence(attempted, -1) or not audio.sequence(produced, -1)
                or produced < attempted or type(history) is not bool):
            return False
        seq = [row[0] for row in self.conn.execute(
            "SELECT chunk_seq FROM audio_frames WHERE turn_id=%s ORDER BY chunk_seq", (turn["turn_id"],),
        )]
        cut = max(produced, turn["last_reported_seq"], seq[-1] if seq else -1)
        through, missing = durable_receipt(seq, cut)
        self.conn.execute(
            """UPDATE speaking_turns SET phase=%s, cut_seq=%s, durable_through=%s, last_attempted_seq=%s,
                      replay_until=%s, capture_tail_unknown=%s WHERE turn_id=%s""",
            ("CLOSED" if cut < 0 and history else "DRAINING", cut, through, attempted,
             self.now + audio.REPLAY_WINDOW if missing else None, not history, turn["turn_id"]),
        )
        for first, last in missing:
            self.conn.execute(
                """INSERT INTO capture_gaps (turn_id, first_seq, last_seq, cause)
                   VALUES (%s,%s,%s,'REVOKE_CUT') ON CONFLICT DO NOTHING""", (turn["turn_id"], first, last),
            )
        audio.turn_receipt(self, turn["turn_id"])
        self.turn = None
        target, session = self.room["pending_device_id"], self.room["pending_session_id"]
        if self.room["state"] == "ACTIVE" and self.eligible(target) and self.members[target]["session_id"] == session:
            self.grant(target)
        else:
            self.transition("PAUSED" if self.room["state"] == "RECOVERING" else None)
        return True

    def heartbeat(self, device, message):
        session = message.get("session_id")
        available = message.get("available")
        if not isinstance(session, str) or not 1 <= len(session) <= 128 or type(available) is not bool:
            return "INVALID"
        member = self.members[device]
        changed = session != member["session_id"]
        availability_changed = self.eligible(device) != available
        nonce = message["message_id"]
        self.conn.execute(
            """INSERT INTO room_presence (room_id,device_id,session_id,nonce,available,seen_at)
               VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (room_id,device_id) DO UPDATE SET
               session_id=EXCLUDED.session_id, nonce=EXCLUDED.nonce, available=EXCLUDED.available, seen_at=EXCLUDED.seen_at""",
            (self.room_id, device, session, nonce, available, self.now),
        )
        member.update(session_id=session, nonce=nonce, available=available, seen_at=self.now)
        turn = self.turn
        if turn and turn["device_id"] == device:
            if turn["phase"] in {"CURRENT", "OFFERED"} and (changed or not available or turn["lease_deadline"] <= self.now):
                self.begin_revoke(None)
                self.broadcast()
                return "ACCEPTED"
            if turn["phase"] == "REVOKING" and changed:
                self.notify(device, "REVOKE_TOKEN", correlation_id=turn["revoke_message_id"],
                            turn_id=turn["turn_id"], token_version=turn["token_version"])
            if (turn["phase"] == "CURRENT" and message.get("turn_id") == turn["turn_id"]
                    and message.get("token_version") == turn["token_version"]):
                reported = message.get("last_produced_chunk_seq", -1)
                if not audio.sequence(reported, -1):
                    reported = -1
                self.conn.execute(
                    """UPDATE speaking_turns SET lease_deadline=%s, last_reported_seq=GREATEST(last_reported_seq,%s)
                       WHERE turn_id=%s""", (self.now + timedelta(milliseconds=LEASE_MS), reported, turn["turn_id"]),
                )
                self.notify(device, "RENEW_TOKEN", turn_id=turn["turn_id"], token_version=turn["token_version"],
                            lease_duration_ms=LEASE_MS, correlation_id=nonce, session_id=session)
        if changed or availability_changed:
            self.broadcast()
        if self.multichannel and self.room["state"] in {"WAITING", "ACTIVE", "PAUSED"} and available:
            self.notify(device, "CAPTURE_CLOCK", correlation_id=nonce, session_id=session)
        elif not self.multichannel and self.passive_allowed(device) and message.get("passive_capable") is True:
            self.notify(device, "MODE_PASSIVE_SENSING", correlation_id=nonce, session_id=session,
                        lease_duration_ms=PASSIVE_LEASE_MS)
        return "ACCEPTED"
