from datetime import datetime, timedelta, timezone
import os

from .storage import artifact_path


def days(category, maximum):
    value = int(os.environ.get(f"TOWER_RETENTION_{category}_DAYS", maximum))
    if not 1 <= value <= maximum:
        raise ValueError(f"Prazo de {category} deve estar entre 1 e {maximum} dias")
    return timedelta(days=value)


def pdf_retention():
    return days("MINUTES", 90)


def discard_expired(repository, *, now=None):
    now = now or datetime.now(timezone.utc)
    audio_limit = now - days("AUDIO", 1)
    text_limit = now - days("TRANSCRIPT", 7)
    pdf_limit = now - pdf_retention()
    with repository.store.connection() as conn:
        rooms = conn.execute(
            """SELECT room_id, ended_at FROM rooms WHERE state='CLOSED' AND ended_at<=%s
               ORDER BY room_id FOR UPDATE""", (max(audio_limit, text_limit, pdf_limit),),
        ).fetchall()
        for room, ended in rooms:
            if ended <= audio_limit:
                conn.execute(
                    """UPDATE audio_frames f SET pcm=NULL,purged_at=%s FROM speaking_turns t
                       WHERE f.turn_id=t.turn_id AND t.room_id=%s AND f.pcm IS NOT NULL""", (now, room),
                )
                conn.execute("DELETE FROM multichannel_chunks WHERE room_id=%s", (room,))
            if ended <= text_limit:
                conn.execute("DELETE FROM multichannel_transcripts t USING transcript_snapshots s "
                             "WHERE t.snapshot_id=s.snapshot_id AND s.room_id=%s", (room,))
                conn.execute("DELETE FROM snapshot_segments WHERE room_id=%s", (room,))
                conn.execute(
                    """DELETE FROM transcript_segments f USING speaking_turns t
                       WHERE f.turn_id=t.turn_id AND t.room_id=%s""", (room,),
                )
                conn.execute(
                    """DELETE FROM outbox WHERE room_id=%s AND (
                         exchange='tower.live.ex' OR routing_key IN ('transcript.final','intent.classify')
                         OR payload->>'command'='TRANSCRIPT_HISTORY')""", (room,),
                )
            if ended <= pdf_limit:
                conn.execute(
                    "UPDATE transcript_snapshots SET metadata=NULL WHERE room_id=%s AND metadata IS NOT NULL",
                    (room,),
                )
                conn.execute(
                    """UPDATE minutes_versions m SET document=NULL,revision_note=NULL
                       FROM transcript_snapshots s WHERE m.snapshot_id=s.snapshot_id AND s.room_id=%s
                       AND (m.document IS NOT NULL OR m.revision_note IS NOT NULL)""", (room,),
                )
                conn.execute(
                    """UPDATE pdf_artifacts p SET expired_at=%s FROM transcript_snapshots s
                       WHERE p.snapshot_id=s.snapshot_id AND s.room_id=%s AND p.expired_at IS NULL""", (now, room),
                )

    # A committed tombstone hides the PDF before file removal. The unlink can be retried after a crash.
    with repository.store.connection() as conn:
        pending = conn.execute(
            """SELECT snapshot_id,version,local_path FROM pdf_artifacts
               WHERE expired_at IS NOT NULL AND removed_at IS NULL FOR UPDATE SKIP LOCKED""",
        ).fetchall()
        failures = 0
        for snapshot, version, path in pending:
            try:
                artifact_path(repository.directory, path).unlink(missing_ok=True)
            except (OSError, ValueError):
                failures += 1
                continue
            conn.execute("UPDATE pdf_artifacts SET removed_at=%s WHERE snapshot_id=%s AND version=%s",
                         (now, snapshot, version))
    return failures
