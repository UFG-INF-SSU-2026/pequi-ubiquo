from datetime import datetime, timedelta, timezone
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
import unittest
from uuid import uuid4

from psycopg.conninfo import make_conninfo
from psycopg.types.json import Jsonb
from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas

from postgres_fixture import PostgresFixture, docker
from tower_minutes.access import history_key, history_room
from tower_minutes.history import History
from tower_minutes.pdf import append_revision
from tower_minutes.retention import discard_expired
from tower_minutes.storage import Minutes, digest
from tower_persistence.profile import Profile
from tower_persistence.store import Store


SECRET = b"x" * 32


def sample_pdf(path):
    canvas = Canvas(str(path))
    canvas.drawString(80, 720, "Registro original")
    canvas.save()


class HistoryTests(unittest.TestCase):
    def test_only_the_issued_key_identifies_a_room(self):
        room = uuid4().hex
        key = history_key(SECRET, room)
        self.assertEqual(history_room(SECRET, key), room)
        for invalid in (key[33:], f"{uuid4().hex}{key[32:]}", history_key(b"z" * 32, room)):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                history_room(SECRET, invalid)

    def test_correction_keeps_original_pages_and_records_previous_hash(self):
        with TemporaryDirectory() as temp:
            original, revised = (Path(temp) / name for name in ("original.pdf", "revisado.pdf"))
            sample_pdf(original)
            original_hash = digest(original)
            previous = {"version": 1, "sha256": original_hash,
                        "metadata": {"title": "Ensaio", "coordinator": "Ana Costa"}}
            append_revision(revised, original, previous, 2, "Corrigir o prazo para sexta-feira.")
            pages = PdfReader(revised).pages
            self.assertEqual(digest(original), original_hash)
            self.assertIn("Registro original", pages[0].extract_text())
            self.assertIn("sexta-feira", pages[1].extract_text())
            self.assertIn(original_hash, pages[1].extract_text())


class HistoryIntegration(PostgresFixture):
    def fixture(self, store, directory, ending):
        room, participant, device, turn, snapshot = (uuid4().hex for _ in range(5))
        store.create_room(room, participant, device, Profile("Ana", "Costa"))

        def capture(tx):
            tx.create_turn(turn, device, 1, ending, phase="CLOSED")
            tx.save_frame(turn, 0, 0, b"\x00\x00")
            tx.save_final_segment(turn, "seg-1", 0, 1, "Registro original", 1)

        store.apply_once(room, "history-fixture", room, capture)
        relative = f"{snapshot}/v1-fixture.pdf"
        pdf = directory / relative
        pdf.parent.mkdir()
        sample_pdf(pdf)
        with store.connection() as conn:
            conn.execute("UPDATE rooms SET state='CLOSED',ended_at=%s WHERE room_id=%s", (ending, room))
            conn.execute(
                "INSERT INTO transcript_snapshots (snapshot_id,room_id,complete,metadata) VALUES (%s,%s,true,%s)",
                (snapshot, room, Jsonb({"coordinator": "Ana Costa", "title": "Ensaio", "ended_at": ending.isoformat()})),
            )
            conn.execute(
                """INSERT INTO snapshot_segments (room_id,snapshot_id,position,turn_id,segment_id,speaker_name)
                   VALUES (%s,%s,0,%s,'seg-1','Ana Costa')""", (room, snapshot, turn),
            )
            conn.execute("INSERT INTO minutes_versions (snapshot_id,version,status,complete) VALUES (%s,1,'READY',true)",
                         (snapshot,))
            conn.execute("INSERT INTO pdf_artifacts (snapshot_id,version,local_path,sha256) VALUES (%s,1,%s,%s)",
                         (snapshot, relative, digest(pdf)))
        return room, snapshot, turn, pdf

    def test_review_permissions_restart_backup_and_expiration(self):
        now = datetime.now(timezone.utc)
        store = Store(self.dsn)
        with TemporaryDirectory() as temp:
            directory = Path(temp) / "atas"
            directory.mkdir()
            repository = Minutes(store, directory)
            room, snapshot, turn, original = self.fixture(store, directory, now)
            other_room, _, _, _ = self.fixture(store, directory, now)
            key = history_key(SECRET, room)
            history = History(repository, SECRET, clock=lambda: now)
            original_hash = digest(original)
            with self.assertRaises(ValueError):
                history.publish(history_key(SECRET, other_room), snapshot, 1, "Outra reunião")
            self.assertEqual(history.publish(key, snapshot, 1, "Novo prazo confirmado."), 2)
            with self.assertRaisesRegex(ValueError, "mais recente"):
                history.publish(key, snapshot, 1, "Versão desatualizada")
            self.assertEqual(digest(original), original_hash)

            docker("restart", self.container)
            type(self).wait_for_db()
            store = Store(self.dsn)
            repository = Minutes(store, directory)
            refreshed = History(repository, SECRET, clock=lambda: now)
            self.assertEqual([row["version"] for row in refreshed.records(key)], [2, 1])
            self.assertEqual(refreshed.save(key, snapshot, 1, Path(temp) / "exportada.pdf"), original_hash)

            docker("exec", self.container, "pg_dump", "-U", "postgres", "-Fc", "-f", "/tmp/history.dump", "tower")
            docker("exec", self.container, "createdb", "-U", "postgres", "tower_history_restored")
            docker("exec", self.container, "pg_restore", "-U", "postgres", "--exit-on-error",
                   "-d", "tower_history_restored", "/tmp/history.dump")
            restored_root = Path(temp) / "restored"
            copytree(directory, restored_root)
            restored = History(Minutes(Store(make_conninfo(self.dsn, dbname="tower_history_restored")), restored_root),
                               SECRET, clock=lambda: now)
            self.assertEqual(restored.save(key, snapshot, 1, Path(temp) / "restaurada.pdf"), original_hash)

            self.assertEqual(discard_expired(repository, now=now + timedelta(days=1)), 0)
            with store.connection() as conn:
                self.assertEqual(conn.execute("SELECT pcm FROM audio_frames WHERE turn_id=%s", (turn,)).fetchone(),
                                 (None,))
                self.assertIsNotNone(conn.execute("SELECT 1 FROM transcript_segments WHERE turn_id=%s", (turn,)).fetchone())
            self.assertEqual(discard_expired(repository, now=now + timedelta(days=7)), 0)
            with store.connection() as conn:
                self.assertIsNone(conn.execute("SELECT 1 FROM transcript_segments WHERE turn_id=%s", (turn,)).fetchone())
            self.assertEqual(digest(original), original_hash)
            self.assertEqual(discard_expired(repository, now=now + timedelta(days=90)), 0)
            self.assertEqual(discard_expired(repository, now=now + timedelta(days=91)), 0)
            self.assertFalse(original.exists())
            self.assertTrue(all(row["expired"] for row in refreshed.records(key)))
            self.assertEqual(refreshed.records(key)[1]["sha256"], original_hash)
            with store.connection() as conn:
                self.assertEqual(conn.execute(
                    "SELECT metadata FROM transcript_snapshots WHERE snapshot_id=%s", (snapshot,),
                ).fetchone(), (None,))
            with self.assertRaises(ValueError):
                refreshed.save(key, snapshot, 1, Path(temp) / "expirada.pdf")
