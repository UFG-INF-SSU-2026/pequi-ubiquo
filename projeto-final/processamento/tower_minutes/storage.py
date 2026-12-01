from datetime import datetime, timezone
from hashlib import file_digest
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from tower_persistence.store import RoomTransaction

from .finalize import BUILD_EXCHANGE, BUILD_ROUTE, RESULT_EXCHANGE, VERSION


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def artifact_path(root, relative):
    root = root.resolve()
    name = Path(relative)
    candidate = (root / name).resolve()
    if name.is_absolute() or not candidate.is_relative_to(root) or candidate.suffix.casefold() != ".pdf":
        raise ValueError("Artefato fora do diretório local de atas")
    return candidate


def artifact_root():
    default = Path(__file__).resolve().parents[2] / "dados" / "atas"
    return Path(os.environ.get("TOWER_MINUTES_DIR", default))


class Minutes:
    def __init__(self, store, directory):
        self.store = store
        self.directory = Path(directory)

    def _active(self, conn, data):
        return conn.execute(
            """SELECT m.status FROM room_finalizations f JOIN rooms r USING (room_id)
               JOIN minutes_versions m ON m.snapshot_id=f.snapshot_id
               WHERE f.room_id=%s AND f.job_id=%s AND f.snapshot_id=%s AND f.stage='BUILDING'
                 AND r.state='FINALIZING' AND m.version=%s""",
            (data["room_id"], data["job_id"], data["snapshot_id"], data["version"]),
        ).fetchone()

    def load(self, room, data):
        if (data.get("schema_version") != 2 or data.get("room_id") != room or data.get("version") != VERSION
                or not isinstance(data.get("job_id"), str) or data.get("message_id") != data["job_id"]
                or not isinstance(data.get("snapshot_id"), str)):
            return "INVALID", None
        with self.store.connection() as conn:
            canonical = conn.execute(
                """SELECT payload FROM outbox WHERE room_id=%s AND event_id=%s AND exchange=%s AND routing_key=%s""",
                (room, data["job_id"], BUILD_EXCHANGE, BUILD_ROUTE),
            ).fetchone()
            if canonical != (data,):
                return "INVALID", None
            if self._active(conn, data) != ("PENDING",):
                return "STALE", None
            complete, meta = conn.execute(
                "SELECT complete,metadata FROM transcript_snapshots WHERE room_id=%s AND snapshot_id=%s",
                (room, data["snapshot_id"]),
            ).fetchone()
            segments = conn.execute(
                """SELECT s.position,t.token_version,s.speaker_name,
                          f.start_offset,f.end_offset,f.text_final
                   FROM snapshot_segments s
                   JOIN transcript_segments f USING (turn_id,segment_id)
                   JOIN speaking_turns t ON t.turn_id=s.turn_id
                   WHERE s.room_id=%s AND s.snapshot_id=%s ORDER BY s.position""",
                (room, data["snapshot_id"]),
            ).fetchall()
        return "PENDING", {**data, "complete": complete, "metadata": meta, "segments": [
            {"evidence": f"E{position + 1:04d}", "turn": turn, "speaker": speaker,
             "start_ms": start // 16, "end_ms": (end + 15) // 16, "text": text}
            for position, turn, speaker, start, end, text in segments
        ]}

    def finish(self, data, *, document=None, pdf=None, code=None):
        room, snapshot, version = data["room_id"], data["snapshot_id"], data["version"]
        ready = code is None
        path = f"{snapshot}/v{version}-{data['job_id']}.pdf"
        checksum = digest(pdf) if ready else None
        with self.store.connection() as conn:
            conn.execute("SELECT 1 FROM rooms WHERE room_id=%s FOR UPDATE", (room,))
            if self._active(conn, data) != ("PENDING",):
                return
            if ready:
                target = artifact_path(self.directory, path)
                target.parent.mkdir(parents=True, exist_ok=True)
                pdf.replace(target)
                conn.execute(
                    """INSERT INTO pdf_artifacts (snapshot_id,version,local_path,sha256) VALUES (%s,%s,%s,%s)""",
                    (snapshot, version, path, checksum),
                )
            status = "READY" if ready else "FAILED"
            conn.execute("UPDATE minutes_versions SET status=%s,document=%s WHERE snapshot_id=%s AND version=%s",
                         (status, Jsonb(document) if ready else None, snapshot, version))
            identifier = uuid4().hex
            result = {"schema_version": 2, "message_id": identifier, "room_id": room, "snapshot_id": snapshot,
                      "job_id": data["job_id"], "version": version, "status": status,
                      "timestamp_utc": datetime.now(timezone.utc).isoformat()}
            if code:
                result["code"] = code
            RoomTransaction(conn, room).enqueue(identifier, RESULT_EXCHANGE,
                                                "minutes.completed" if ready else "minutes.failed", result)

    def available(self, snapshot=None, version=None, *, cutoff=None):
        with self.store.connection() as conn, conn.cursor(row_factory=dict_row) as cursor:
            return cursor.execute(
                """SELECT p.snapshot_id,p.version,p.local_path,p.sha256,m.complete,s.metadata,r.room_id,p.created_at
                   FROM pdf_artifacts p JOIN minutes_versions m USING (snapshot_id,version)
                   JOIN transcript_snapshots s USING (snapshot_id) JOIN rooms r USING (room_id)
                   WHERE m.status='READY' AND r.state='CLOSED' AND s.metadata IS NOT NULL
                     AND p.expired_at IS NULL AND (%s::timestamptz IS NULL OR r.ended_at>%s)
                     AND (%s::text IS NULL OR p.snapshot_id=%s) AND (%s::integer IS NULL OR p.version=%s)
                   ORDER BY p.created_at DESC,p.snapshot_id,p.version DESC""",
                (cutoff, cutoff, snapshot, snapshot, version, version),
            ).fetchall()

    def save(self, snapshot, version, destination):
        available = self.available(snapshot, version)
        if not available:
            raise ValueError("A ata ainda não está disponível para salvar")
        return self.copy_artifact(available[0], destination)

    def copy_artifact(self, record, destination):
        source = artifact_path(self.directory, record["local_path"])
        destination = Path(destination)
        if (not destination.is_absolute() or destination.suffix.casefold() != ".pdf"
                or destination.resolve().is_relative_to(self.directory.resolve())):
            raise ValueError("Escolha um PDF fora do diretório de artefatos")
        with TemporaryDirectory(dir=destination.parent) as staging:
            copy = Path(staging) / "ata.pdf"
            with source.open("rb") as original, copy.open("wb") as stream:
                while data := original.read(256 * 1024):
                    stream.write(data)
            if digest(copy) != record["sha256"]:
                raise ValueError("O PDF local diverge do hash da versão")
            copy.replace(destination)
        return record["sha256"]
