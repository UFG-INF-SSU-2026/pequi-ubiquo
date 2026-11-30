from datetime import datetime, timedelta, timezone
from uuid import uuid4

import psycopg
from psycopg.conninfo import make_conninfo
from postgres_fixture import PostgresFixture, docker

from tower_persistence.migrate import migrate
from tower_persistence.profile import Profile
from tower_persistence.store import Store


class PostgresTests(PostgresFixture):
    def setUp(self):
        self.room_id = uuid4().hex
        self.participant_id = uuid4().hex
        self.device_id = uuid4().hex
        self.turn_id = uuid4().hex
        self.store = Store(self.dsn)
        self.store.create_room(self.room_id, self.participant_id, self.device_id,
                               Profile("Ana Luísa", "da Costa"))

    def open_turn(self, tx):
        lease_deadline = datetime.now(timezone.utc) + timedelta(minutes=1)
        tx.create_turn(self.turn_id, self.device_id, 1, lease_deadline)
        tx.transition(0, "ACTIVE", self.turn_id)

    def test_empty_migrations_profile_and_room_constraints(self):
        migrate(self.dsn)  # reexecutar deve ser seguro
        self.assertEqual(self.store.read_profile(self.participant_id), "Ana Luísa da Costa")
        self.store.add_participant(self.room_id, uuid4().hex, uuid4().hex, Profile("Ana Luísa", "da Costa"))
        foreign_device = uuid4().hex
        self.store.create_room(uuid4().hex, uuid4().hex, foreign_device, Profile("Olívia", "Lima"))
        with self.assertRaises(psycopg.errors.ForeignKeyViolation):
            self.store.apply_once(self.room_id, "test", "foreign-" + self.room_id,
                                  lambda tx: tx.create_turn(self.turn_id, foreign_device, 1,
                                                            datetime.now(timezone.utc)))
        self.store.apply_once(self.room_id, "test", "open-" + self.room_id, self.open_turn)
        with self.assertRaises(psycopg.errors.UniqueViolation):
            self.store.apply_once(self.room_id, "test", "second-" + self.room_id,
                                  lambda tx: tx.create_turn(uuid4().hex, self.device_id, 2,
                                                            datetime.now(timezone.utc)))

    def test_backup_and_restore_to_new_database(self):
        self.store.apply_once(self.room_id, "test", "open-" + self.room_id, self.open_turn)
        docker("exec", self.container, "pg_dump", "-U", "postgres", "-Fc", "-f", "/tmp/tower.dump", "tower")
        docker("exec", self.container, "createdb", "-U", "postgres", "tower_restored")
        docker("exec", self.container, "pg_restore", "-U", "postgres", "--exit-on-error",
               "-d", "tower_restored", "/tmp/tower.dump")
        restored = Store(make_conninfo(self.dsn, dbname="tower_restored"))
        self.assertEqual(restored.read_room(self.room_id), ("ACTIVE", 1, self.turn_id))
        self.assertEqual(restored.read_profile(self.participant_id), "Ana Luísa da Costa")

    def test_rollback_duplicate_and_restart_between_commit_and_publish(self):
        event_id = "turn-" + self.room_id

        def start_turn(tx):
            self.open_turn(tx)
            tx.enqueue(event_id, "tower.control.ex", "room.fixture.all", {"version": 1})

        def crash_before_commit(tx):
            start_turn(tx)
            raise RuntimeError("interrupção")

        with self.store.session():
            with self.assertRaisesRegex(RuntimeError, "interrupção"):
                self.store.apply_once(self.room_id, "orquestrador", event_id, crash_before_commit)
            self.assertEqual(self.store.apply_once(self.room_id, "orquestrador", event_id, start_turn), (True, None))
        docker("restart", self.container)
        type(self).wait_for_db()
        recovered = Store(self.dsn)
        self.assertEqual(recovered.read_room(self.room_id), ("ACTIVE", 1, self.turn_id))
        self.assertEqual(recovered.apply_once(self.room_id, "orquestrador", event_id, start_turn), (False, None))

        def unconfirmed(event):
            raise ConnectionError("publicação sem confirmação")

        with self.assertRaises(ConnectionError):
            recovered.publish_next(unconfirmed, retry_delay=0)
        sent = []
        self.assertTrue(recovered.publish_next(sent.append))
        self.assertEqual([(event.event_id, event.payload) for event in sent],
                         [(event_id, {"version": 1})])
        self.assertFalse(recovered.publish_next(sent.append))

    def test_frame_and_final_segment_have_independent_idempotency_keys(self):
        self.store.apply_once(self.room_id, "test", "open-" + self.room_id, self.open_turn)

        def persist(tx):
            frame = tx.save_frame(self.turn_id, 0, 0, b"\x00\x00")
            final = tx.save_final_segment(self.turn_id, "seg-1", 0, 1, "Olá", 1)
            return frame, final

        self.assertEqual(self.store.apply_once(self.room_id, "test", "m1-" + self.room_id, persist),
                         (True, (True, True)))
        self.assertEqual(self.store.apply_once(self.room_id, "test", "m2-" + self.room_id, persist),
                         (True, (False, False)))
        with self.assertRaises(ValueError):
            self.store.apply_once(self.room_id, "test", "m3-" + self.room_id,
                                  lambda tx: tx.save_frame(self.turn_id, 0, 0, b"\xff\xff"))
