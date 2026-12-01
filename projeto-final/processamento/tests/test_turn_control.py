from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from postgres_fixture import PostgresFixture
from tower_control.control import RoomControl, durable_receipt
from tower_persistence.profile import Profile
from tower_persistence.store import Store


class RoomControlTests(PostgresFixture):
    def setUp(self):
        self.room = uuid4().hex
        self.coord, self.member, self.other = (uuid4().hex for _ in range(3))
        self.store = Store(self.dsn)
        self.store.create_room(self.room, uuid4().hex, self.coord, Profile("Ana", "Silva"))
        self.store.add_participant(self.room, uuid4().hex, self.member, Profile("João", "Costa"))
        self.store.add_participant(self.room, uuid4().hex, self.other, Profile("Maria", "Lima"))
        self.now = datetime(2026, 11, 29, tzinfo=timezone.utc)
        self.control = RoomControl(self.store, lambda: self.now)
        for device in (self.coord, self.member, self.other):
            self.heartbeat(device)

    def send(self, device, route, **body):
        body.setdefault("message_id", uuid4().hex)
        return self.control.receive(self.room, device, route, {"schema_version": 2, "room_id": self.room, **body})

    def heartbeat(self, device, available=True, **body):
        return self.send(device, "device.heartbeat", session_id=f"session-{device}", available=available, **body)

    def command(self, actor, action, **body):
        body.setdefault("expected_room_version", self.snapshot()["room_version"])
        return self.send(actor, "room.command", action=action, actor_id=actor, **body)

    def snapshot(self):
        return self.control.snapshot(self.room)

    def ack(self, device, turn, action, **body):
        correlation = turn["grant_message_id"] if action == "ACK_ACTIVE" else turn["revoke_message_id"]
        return self.send(device, "device.ack", ack=action, turn_id=turn["turn_id"],
                         token_version=turn["token_version"], correlation_id=correlation, **body)

    def activate(self, actor, action="START", **body):
        self.assertEqual(self.command(actor, action, **body), "ACCEPTED")
        turn = self.snapshot()["turn"]
        self.assertEqual(turn["phase"], "OFFERED")
        self.assertEqual(self.ack(turn["device_id"], turn, "ACK_ACTIVE"), "ACCEPTED")
        return self.snapshot()["turn"]

    def test_roles_replays_and_out_of_room_identity(self):
        self.assertEqual(self.command(self.member, "START"), "REJECTED")
        self.assertEqual(self.command("stranger", "START"), "REJECTED")
        version = self.snapshot()["room_version"]
        self.assertEqual(self.command(self.coord, "START", message_id="retry", expected_room_version=version), "ACCEPTED")
        self.assertEqual(self.command(self.coord, "START", message_id="retry", expected_room_version=version), "DUPLICATE")
        self.assertEqual(self.command(self.coord, "PAUSE", expected_room_version=version), "STALE_STATE")

    def test_handoff_requires_matched_ack_and_rechecks_destination(self):
        initial = self.activate(self.coord)
        self.heartbeat(self.member, False)
        self.assertEqual(self.command(self.coord, "HANDOFF", target_device_id=self.member), "TARGET_UNAVAILABLE")
        self.assertEqual(self.snapshot()["turn"]["turn_id"], initial["turn_id"])
        self.heartbeat(self.member)
        self.assertEqual(self.command(self.coord, "HANDOFF", target_device_id=self.member), "ACCEPTED")
        waiting = self.snapshot()["turn"]
        self.assertEqual(waiting["phase"], "REVOKING")
        self.assertEqual(self.ack(self.other, waiting, "ACK_REVOKED", last_attempted_chunk_seq=-1), "REJECTED")
        self.now += timedelta(seconds=12)
        self.control.tick(self.room)
        self.assertEqual(self.snapshot()["turn"]["turn_id"], initial["turn_id"])
        self.assertEqual(self.ack(self.coord, waiting, "ACK_REVOKED", last_attempted_chunk_seq=-1), "ACCEPTED")
        self.assertIsNone(self.snapshot()["turn"])

    def test_concurrent_handoff_then_end_suppresses_new_grant(self):
        self.activate(self.coord)
        version = self.snapshot()["room_version"]
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda target: self.command(
                self.coord, "HANDOFF", target_device_id=target, expected_room_version=version,
            ), (self.member, self.other)))
        self.assertCountEqual(results, ["ACCEPTED", "STALE_STATE"])
        self.assertEqual(self.command(self.coord, "END"), "ACCEPTED")
        turn = self.snapshot()["turn"]
        self.assertEqual(self.ack(self.coord, turn, "ACK_REVOKED", last_attempted_chunk_seq=-1), "ACCEPTED")
        self.assertEqual(self.snapshot()["state"], "FINALIZING")
        self.assertIsNone(self.snapshot()["turn"])

    def test_receipt_and_voluntary_release_without_available_coordinator(self):
        self.activate(self.coord)
        self.command(self.coord, "HANDOFF", target_device_id=self.member)
        self.ack(self.coord, self.snapshot()["turn"], "ACK_REVOKED", last_attempted_chunk_seq=-1)
        self.ack(self.member, self.snapshot()["turn"], "ACK_ACTIVE")
        turn = self.snapshot()["turn"]
        self.store.apply_once(self.room, "test", "frames-" + self.room, lambda tx: [
            tx.save_frame(turn["turn_id"], index, index, b"\0\0") for index in (0, 2)
        ])
        self.heartbeat(self.coord, False)
        self.assertEqual(self.command(self.member, "RELEASE_TURN", expected_turn_id=turn["turn_id"],
                                      expected_token_version=turn["token_version"]), "ACCEPTED")
        self.ack(self.member, self.snapshot()["turn"], "ACK_REVOKED", last_attempted_chunk_seq=3)
        self.assertEqual(self.snapshot()["state"], "ACTIVE")
        self.assertIsNone(self.snapshot()["turn"])
        with self.control._connect() as conn:
            self.assertEqual(conn.execute("SELECT cut_seq, durable_through FROM speaking_turns WHERE turn_id=%s",
                                          (turn["turn_id"],)).fetchone(), (3, 0))
        self.assertEqual(durable_receipt([0, 2], 3), (0, [(1, 1), (3, 3)]))

    def test_concurrent_pause_and_end_close_only_the_current_version(self):
        self.activate(self.coord)
        version = self.snapshot()["room_version"]
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = dict(zip(("PAUSE", "END"), pool.map(
                lambda action: self.command(self.coord, action, expected_room_version=version),
                ("PAUSE", "END"),
            )))
        self.assertCountEqual(results.values(), ["ACCEPTED", "STALE_STATE"])
        if results["END"] == "STALE_STATE":
            self.assertEqual(self.snapshot()["state"], "PAUSED")
            self.assertEqual(self.command(self.coord, "END"), "ACCEPTED")
        turn = self.snapshot()["turn"]
        self.assertEqual(self.ack(self.coord, turn, "ACK_REVOKED", last_attempted_chunk_seq=-1), "ACCEPTED")
        self.assertEqual(self.snapshot()["state"], "FINALIZING")
        self.assertIsNone(self.snapshot()["turn"])

    def test_pause_and_restart_preserve_text_and_require_new_authorization(self):
        turn = self.activate(self.coord)
        self.store.apply_once(self.room, "test", "final-" + self.room,
                              lambda tx: tx.save_final_segment(turn["turn_id"], "first", 0, 1, "Olá", 1))
        self.command(self.coord, "HANDOFF", target_device_id=self.member)
        self.assertEqual(self.command(self.coord, "PAUSE"), "ACCEPTED")
        self.assertEqual(self.command(self.coord, "RESUME"), "REJECTED")
        self.ack(self.coord, self.snapshot()["turn"], "ACK_REVOKED", last_attempted_chunk_seq=-1)
        self.assertIsNone(self.snapshot()["turn"])
        before_restart = self.activate(self.coord, "RESUME")
        self.control.recover(self.room)
        self.assertEqual(self.snapshot()["state"], "RECOVERING")
        self.assertEqual(self.ack(self.coord, self.snapshot()["turn"], "ACK_REVOKED",
                                  last_attempted_chunk_seq=-1), "ACCEPTED")
        self.assertEqual(self.snapshot()["state"], "PAUSED")
        with self.control._connect() as conn:
            self.assertEqual(conn.execute("SELECT text_final FROM transcript_segments WHERE turn_id=%s",
                                          (turn["turn_id"],)).fetchone(), ("Olá",))
        resumed = self.activate(self.coord, "RESUME")
        self.assertGreater(resumed["token_version"], before_restart["token_version"])
