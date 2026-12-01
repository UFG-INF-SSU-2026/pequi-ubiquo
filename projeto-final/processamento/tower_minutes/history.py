from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import os

from psycopg.rows import dict_row

from .access import history_room
from .pdf import append_revision
from .retention import pdf_retention
from .storage import artifact_path, digest


class History:
    def __init__(self, repository, secret, *, clock=None):
        if len(secret) < 32:
            raise ValueError("A chave do ingresso deve ter pelo menos 32 bytes")
        self.repository = repository
        self.secret = secret
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.retention = pdf_retention()

    def _records(self, conn, key):
        room = history_room(self.secret, key)
        cutoff = self.clock() - self.retention
        with conn.cursor(row_factory=dict_row) as cursor:
            return cursor.execute(
                """SELECT p.snapshot_id,p.version,p.local_path,p.sha256,m.complete,
                          CASE WHEN p.expired_at IS NULL AND r.ended_at>%s THEN s.metadata END AS metadata,
                          r.room_id,r.ended_at,r.coordinator_participant_id,p.created_at,m.parent_version,
                          CASE WHEN p.expired_at IS NULL AND r.ended_at>%s THEN m.revision_note END AS revision_note,
                          p.expired_at IS NOT NULL OR r.ended_at<=%s AS expired,c.full_name AS revised_by
                   FROM pdf_artifacts p JOIN minutes_versions m USING (snapshot_id,version)
                   JOIN transcript_snapshots s USING (snapshot_id) JOIN rooms r USING (room_id)
                   LEFT JOIN participants c ON c.participant_id=m.revised_by
                   WHERE r.room_id=%s AND r.state='CLOSED' AND r.ended_at IS NOT NULL AND m.status='READY'
                     AND EXISTS (SELECT 1 FROM devices d WHERE d.room_id=r.room_id
                                 AND d.participant_id=r.coordinator_participant_id AND d.revoked_at IS NULL)
                   ORDER BY p.version DESC""",
                (cutoff, cutoff, cutoff, room),
            ).fetchall()

    def records(self, key):
        with self.repository.store.connection() as conn:
            return self._records(conn, key)

    def save(self, key, snapshot, version, destination):
        with self.repository.store.connection() as conn:
            self._lock(conn, key)
            record = next((row for row in self._records(conn, key)
                           if row["snapshot_id"] == snapshot and row["version"] == version), None)
            if not record or record["expired"]:
                raise ValueError("PDF indisponível para esta chave ou fora do prazo de retenção")
            return self.repository.copy_artifact(record, destination)

    def _lock(self, conn, key):
        room = history_room(self.secret, key)
        conn.execute("SELECT 1 FROM rooms WHERE room_id=%s FOR UPDATE", (room,))

    def publish(self, key, snapshot, parent, note):
        note = note.strip()
        if not 1 <= len(note) <= 3000:
            raise ValueError("Escreva uma correção de 1 a 3.000 caracteres")
        directory = self.repository.directory
        with self.repository.store.connection() as conn:
            self._lock(conn, key)
            rows = self._records(conn, key)
            if not rows or rows[0]["expired"] or rows[0]["snapshot_id"] != snapshot:
                raise ValueError("Ata indisponível para esta chave ou fora do prazo de retenção")
            previous = rows[0]
            if previous["version"] != parent:
                raise ValueError("Existe uma versão mais recente. Atualize o histórico.")
            source = artifact_path(directory, previous["local_path"])
            if digest(source) != previous["sha256"]:
                raise ValueError("O PDF de origem diverge do hash registrado")
            version = parent + 1
            relative = f"{snapshot}/v{version}-revisao.pdf"
            target = artifact_path(directory, relative)
            with TemporaryDirectory(dir=directory) as staging:
                copy = Path(staging) / "ata.pdf"
                append_revision(copy, source, previous, version, note)
                with copy.open("r+b") as stream:
                    os.fsync(stream.fileno())
                checksum = digest(copy)
                conn.execute(
                    """INSERT INTO minutes_versions
                         (snapshot_id,version,status,complete,parent_version,revised_by,revision_note)
                       VALUES (%s,%s,'READY',%s,%s,%s,%s)""",
                    (snapshot, version, previous["complete"], parent, previous["coordinator_participant_id"], note),
                )
                conn.execute(
                    "INSERT INTO pdf_artifacts (snapshot_id,version,local_path,sha256) VALUES (%s,%s,%s,%s)",
                    (snapshot, version, relative, checksum),
                )
                copy.replace(target)
            return version
