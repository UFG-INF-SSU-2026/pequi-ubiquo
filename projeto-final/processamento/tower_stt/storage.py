from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4

from psycopg.rows import dict_row

from tower_control.audio import SAMPLES_PER_FRAME
from tower_persistence.store import RoomTransaction

from .incremental import MAX_WINDOW, OVERLAP, RATE


EXCHANGE = "tower.stt.ex"
LIVE_EXCHANGE = "tower.live.ex"
PAGE_SIZE = 40
FINAL_ROUTE = "transcript.final"
PARTIAL_ROUTE = "transcript.partial"
DRAIN_ROUTE = "stt.drained"


@dataclass(frozen=True)
class Window:
    start: int
    pcm: bytes
    last_arrival: datetime | None
    sealed: bool
    next_cursor: int | None
    drained: bool

    @property
    def end(self):
        return self.start + len(self.pcm) // 2


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def envelope(turn, **fields):
    return {"schema_version": 2, "message_id": uuid4().hex, "room_id": turn["room_id"],
            "turn_id": turn["turn_id"], "token_version": turn["token_version"], "timestamp_utc": timestamp(), **fields}


def segment(start, end, text, revision, segment_id, **fields):
    return {"segment_id": segment_id, "start_ms": start * 1000 // RATE, "end_ms": (end * 1000 + RATE - 1) // RATE,
            "text": text, "revision": revision, **fields}


def live_route(room):
    return f"room.{room}.transcript"


class Transcripts:
    def __init__(self, store):
        self.store = store

    def turns(self, room, *, final_only=False):
        with self.store.connection() as conn, conn.cursor(row_factory=dict_row) as cursor:
            return cursor.execute(
                """SELECT t.*, COALESCE(st.cursor_sample, finals.offset, 0) AS cursor,
                          COALESCE(st.revision, finals.revision, 0) AS revision
                   FROM speaking_turns t JOIN rooms r ON r.room_id=t.room_id
                   LEFT JOIN stt_progress st USING (turn_id)
                   LEFT JOIN LATERAL (
                     SELECT max(end_offset) AS offset, max(revision) AS revision
                     FROM transcript_segments f WHERE f.turn_id=t.turn_id
                   ) finals ON st.turn_id IS NULL
                   WHERE t.room_id=%s AND t.phase IN ('CURRENT','REVOKING','DRAINING')
                     AND (NOT %s OR (r.state='FINALIZING' AND r.current_turn_id IS NULL AND t.phase='DRAINING'))
                     AND st.drained_at IS NULL ORDER BY t.token_version""",
                (room, final_only),
            ).fetchall()

    def window(self, turn, *, block_samples=None):
        cursor = turn["cursor"]
        first = cursor // SAMPLES_PER_FRAME
        context = cursor if block_samples is not None else max(0, cursor - OVERLAP)
        context_seq = context // SAMPLES_PER_FRAME
        limit = (cursor + (block_samples or MAX_WINDOW) - 1) // SAMPLES_PER_FRAME
        closed = turn["phase"] == "DRAINING"
        with self.store.connection() as conn:
            frames = conn.execute(
                """SELECT chunk_seq, sample_offset, pcm, admitted_at FROM audio_frames
                   WHERE turn_id=%s AND chunk_seq BETWEEN %s AND %s ORDER BY chunk_seq""",
                (turn["turn_id"], context_seq, limit),
            ).fetchall()
            # Use explicit loss evidence before advancing across a missing range.
            gap = conn.execute(
                """SELECT first_seq,last_seq FROM capture_gaps WHERE turn_id=%s
                   AND disposition IN ('IRRECOVERABLE','ACCEPTED') AND last_seq >= %s
                   ORDER BY first_seq LIMIT 1""", (turn["turn_id"], first),
            ).fetchone() if closed else None
        available = {seq: (offset, pcm, arrival) for seq, offset, pcm, arrival in frames if pcm is not None}
        start_seq = context_seq if context_seq in available else first
        if first not in available or cursor >= available[first][0] + len(available[first][1]) // 2:
            if gap and gap[0] <= first <= gap[1]:
                return Window(cursor, b"", None, False, (gap[1] + 1) * SAMPLES_PER_FRAME, False)
            drained = closed and (first > turn["cut_seq"] or
                                   (first == turn["cut_seq"] and first in available
                                    and cursor >= available[first][0] + len(available[first][1]) // 2))
            return Window(cursor, b"", None, False, None, drained)

        pcm = []
        arrivals = []
        next_seq = start_seq
        while next_seq in available:
            offset, data, arrival = available[next_seq]
            pcm.append(data)
            arrivals.append(arrival)
            next_seq += 1
        start = available[start_seq][0]
        sealed = closed and (next_seq > turn["cut_seq"] or (gap and next_seq == gap[0]))
        joined = b"".join(pcm)
        if block_samples is not None:
            offset = (cursor - start) * 2
            joined = joined[offset:offset + block_samples * 2]
            start = cursor
        return Window(start, joined, max(arrivals), bool(sealed), None, False)

    def commit(self, turn, next_cursor, stable, remaining, window, *, clear=False, voice_boundary=False):
        """Persist the cursor, revisions, final text and its outbox under the same room lock."""
        room, turn_id, cursor = turn["room_id"], turn["turn_id"], turn["cursor"]
        revision = turn["revision"]
        partial = None
        with self.store.connection() as conn:
            conn.execute("SELECT 1 FROM rooms WHERE room_id=%s FOR UPDATE", (room,))
            previous = conn.execute("SELECT cursor_sample,revision,drained_at FROM stt_progress WHERE turn_id=%s",
                                    (turn_id,)).fetchone()
            if previous and previous != (cursor, revision, None):
                return False, None
            tx = RoomTransaction(conn, room)
            if stable:
                revision += 1
                start, end, text = words_span(stable)
                segment_id = f"seg-{cursor}"
                tx.save_final_segment(turn_id, segment_id, start, end, text, revision)
                final = envelope(turn, **segment(start, end, text, revision, segment_id, status="FINAL"))
                tx.enqueue(final["message_id"], EXCHANGE, FINAL_ROUTE, final)
            if remaining or clear:
                revision += 1
                start, end, text = words_span(remaining) if remaining else (next_cursor, window.end, "")
                partial = envelope(turn, **segment(start, end, text, revision, f"seg-{next_cursor}", status="PARTIAL"),
                                   source_end_ms=(window.end * 1000 + RATE - 1) // RATE)
            drained_at = timestamp() if window.drained else None
            if drained_at:
                gaps = [{"first_seq": a, "last_seq": b} for a, b in conn.execute(
                    """SELECT first_seq,last_seq FROM capture_gaps WHERE turn_id=%s
                       AND disposition IN ('IRRECOVERABLE','ACCEPTED') ORDER BY first_seq""", (turn_id,),
                )]
                drained = envelope(turn, last_durably_admitted_contiguous_seq=turn["durable_through"],
                                   gaps=gaps, capture_tail_unknown=turn["capture_tail_unknown"], finals_persisted=True)
                tx.enqueue(drained["message_id"], EXCHANGE, DRAIN_ROUTE, drained)
            conn.execute(
                """INSERT INTO stt_progress (turn_id,cursor_sample,revision,drained_at) VALUES (%s,%s,%s,%s)
                   ON CONFLICT (turn_id) DO UPDATE SET cursor_sample=EXCLUDED.cursor_sample,
                       revision=EXCLUDED.revision,drained_at=EXCLUDED.drained_at""",
                (turn_id, next_cursor, revision, drained_at),
            )
            if voice_boundary:
                conn.execute(
                    """UPDATE stt_progress SET voice_boundary=%s,voice_boundary_at=clock_timestamp()
                       WHERE turn_id=%s AND voice_boundary < %s""", (window.end, turn_id, window.end),
                )
        return True, partial


def words_span(words):
    return words[0].start, max(word.end for word in words), "".join(word.text for word in words).strip()


def final_page(conn, room, after):
    rows = conn.execute(
        """SELECT t.turn_id,t.token_version,COALESCE(p.full_name, 'Captação'),f.segment_id,f.start_offset,f.end_offset,
                  f.text_final,f.revision,f.final_sequence
           FROM transcript_segments f JOIN speaking_turns t USING (turn_id)
           JOIN devices d ON (d.room_id,d.device_id)=(t.room_id,t.device_id)
           JOIN participants p ON (p.room_id,p.participant_id)=(d.room_id,d.participant_id)
           WHERE t.room_id=%s AND f.final_sequence > %s ORDER BY f.final_sequence LIMIT %s""",
        (room, after, PAGE_SIZE + 1),
    ).fetchall()
    return [
        segment(start, end, text, revision, key, status="FINAL", turn_id=turn, token_version=token, speaker=name,
                final_sequence=sequence)
        for turn, token, name, key, start, end, text, revision, sequence in rows[:PAGE_SIZE]
    ], len(rows) > PAGE_SIZE
