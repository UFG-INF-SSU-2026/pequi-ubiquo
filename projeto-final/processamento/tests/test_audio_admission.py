from datetime import datetime, timedelta, timezone
from hashlib import sha256
from uuid import uuid4

import psycopg
from pika.data import LongLong

from postgres_fixture import PostgresFixture
from tower_control.control import RoomControl
from tower_persistence.profile import Profile
from tower_persistence.store import Store


class AudioAdmissionTests(PostgresFixture):
    def setUp(self):
        self.room, self.device, self.other = (uuid4().hex for _ in range(3))
        self.now = datetime.now(timezone.utc)
        self.store = Store(self.dsn)
        self.store.create_room(self.room, uuid4().hex, self.device, Profile("Ana", "Silva"))
        self.store.add_participant(self.room, uuid4().hex, self.other, Profile("Eva", "Lima"))
        self.control = RoomControl(self.store, lambda: self.now)
        self.send("device.heartbeat", session_id="first-session", available=True)
        self.command("START")
        self.turn = self.control.snapshot(self.room)["turn"]
        self.ack("ACK_ACTIVE", self.turn["grant_message_id"])
        self.pcm = b"\x34\x12" * 8000

    def send(self, route, **fields):
        return self.control.receive(self.room, self.device, route, {
            "schema_version": 2, "message_id": uuid4().hex, "room_id": self.room, **fields,
        })

    def command(self, action):
        self.assertEqual(self.send("room.command", action=action,
                                   expected_room_version=self.control.snapshot(self.room)["room_version"]), "ACCEPTED")

    def ack(self, action, correlation, **fields):
        self.assertEqual(self.send("device.ack", ack=action, correlation_id=correlation,
                                   turn_id=self.turn["turn_id"], token_version=self.turn["token_version"], **fields),
                         "ACCEPTED")

    def frame(self, seq, pcm=None, actor=None, **fields):
        pcm = self.pcm if pcm is None else pcm
        headers = {
            "schema_version": 2, "message_id": f"frame-{seq}", "room_id": self.room,
            "device_id": self.device, "turn_id": self.turn["turn_id"], "token_version": self.turn["token_version"],
            "session_id": "first-session", "chunk_seq": seq, "sample_offset": seq * 8000,
            "sample_rate": 16000, "channels": 1, "format": "pcm_s16le",
            "duration_ms": (len(pcm) + 31) // 32, "final": len(pcm) < 16000,
            "timestamp_utc": self.now.isoformat(), **fields,
        }
        return self.control.receive_audio(self.room, actor or self.device, headers, pcm)

    def revoke(self, attempted, produced, history=True):
        self.command("PAUSE")
        turn = self.control.snapshot(self.room)["turn"]
        self.ack("ACK_REVOKED", turn["revoke_message_id"], last_attempted_chunk_seq=attempted,
                 last_produced_chunk_seq=produced, capture_history_available=history)

    def select(self, sql, *params):
        with psycopg.connect(self.dsn) as conn:
            return conn.execute(sql, params).fetchall()

    def receipt(self, kind):
        return self.select(
            "SELECT payload FROM outbox WHERE room_id=%s AND payload->>'command'=%s ORDER BY sequence DESC LIMIT 1",
            self.room, kind,
        )[0][0]

    def test_validates_identity_format_cut_and_recovers_reordered_audio(self):
        self.assertEqual(self.frame(0, actor=self.other), "INVALID")
        self.assertEqual(self.frame(0, session_id="wrong"), "REJECTED")
        self.assertEqual(self.frame(0, sample_offset=1), "INVALID")
        self.assertEqual(self.frame(0, sample_offset=False), "INVALID")
        self.assertEqual(self.frame(0, self.pcm[:-1]), "INVALID")
        self.assertEqual(self.frame(2), "ADMITTED")
        self.assertEqual(self.receipt("AUDIO_ADMISSION")["last_durably_admitted_contiguous_seq"], -1)
        self.assertEqual(self.frame(LongLong(0), sample_offset=LongLong(0),
                                    token_version=LongLong(self.turn["token_version"]),
                                    extra=b"unrecognized header"), "ADMITTED")
        self.assertEqual(self.frame(0), "ALREADY_ADMITTED")
        self.assertEqual(self.frame(0, b"\0" * 16000), "REJECTED")
        self.assertEqual(self.frame(3, b"\x11\x22" * 100), "DEFERRED")
        self.revoke(2, 3)
        self.send("device.heartbeat", session_id="reconnected", available=True)
        self.command("GET_STATE")
        receipt = self.receipt("TURN_RECEIPT")
        self.assertEqual((receipt["last_attempted_chunk_seq"], receipt["cut_seq"], receipt["gaps"]), (2, 3, [[1, 1], [3, 3]]))
        self.assertEqual(self.frame(4), "REJECTED")
        self.assertEqual(self.frame(3, b"\x11\x22" * 100), "ADMITTED")
        self.assertEqual(self.frame(1), "ADMITTED")
        self.assertEqual(self.receipt("AUDIO_ADMISSION")["last_durably_admitted_contiguous_seq"], 3)
        self.assertEqual(self.select(
            "SELECT chunk_seq, byte_size, sha256 FROM audio_frames WHERE turn_id=%s ORDER BY chunk_seq",
            self.turn["turn_id"],
        ), [(index, 16000, sha256(self.pcm).hexdigest()) for index in range(3)]
           + [(3, 200, sha256(b"\x11\x22" * 100).hexdigest())])
        self.assertEqual(self.select("SELECT disposition FROM capture_gaps WHERE turn_id=%s ORDER BY first_seq",
                                     self.turn["turn_id"]), [("RECOVERED",), ("RECOVERED",)])

    def test_marks_gap_irrecoverable_and_recovers_outbox_after_failure(self):
        self.assertEqual(self.frame(0), "ADMITTED")
        self.heartbeat_progress(3)
        self.revoke(-1, -1, history=False)
        self.assertTrue(self.receipt("TURN_RECEIPT")["capture_tail_unknown"])
        self.assertEqual(self.receipt("TURN_RECEIPT")["gaps"], [[1, 3]])
        self.assertEqual(self.frame(2), "ADMITTED")
        self.now += timedelta(seconds=31)
        self.assertEqual(self.frame(1), "REJECTED")
        self.control.tick(self.room)
        self.assertEqual(self.select(
            "SELECT first_seq,last_seq,disposition FROM capture_gaps WHERE turn_id=%s ORDER BY first_seq",
            self.turn["turn_id"],
        ), [(1, 1, "IRRECOVERABLE"), (2, 2, "RECOVERED"), (3, 3, "IRRECOVERABLE")])
        receipt = self.receipt("TURN_RECEIPT")
        self.assertEqual(receipt["gaps"], [])
        self.assertEqual(receipt["irrecoverable_gaps"], [[1, 1], [3, 3]])
        seen = []

        def fail(event):
            seen.append(event)
            raise ConnectionError("STT indisponível após o commit")

        with self.assertRaises(ConnectionError):
            self.store.publish_next(fail, retry_delay=0, exchange="tower.audio.ex")
        self.assertTrue(Store(self.dsn).publish_next(seen.append, exchange="tower.audio.ex"))
        self.assertEqual(seen[0], seen[1])
        self.assertEqual((seen[1].body, seen[1].payload["chunk_seq"]), (self.pcm, 0))

    def heartbeat_progress(self, seq):
        self.assertEqual(self.send("device.heartbeat", session_id="first-session", available=True,
                                   turn_id=self.turn["turn_id"], token_version=self.turn["token_version"],
                                   last_produced_chunk_seq=seq), "ACCEPTED")
