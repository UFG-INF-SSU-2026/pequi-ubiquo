from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from threading import local
from typing import Callable

import psycopg
from psycopg.types.json import Jsonb

from .profile import Profile


@dataclass(frozen=True)
class Event:
    event_id: str
    room_id: str
    exchange: str
    routing_key: str
    payload: dict
    body: bytes | None = None


class RoomTransaction:
    def __init__(self, conn: psycopg.Connection, room_id: str):
        self.conn = conn
        self.room_id = room_id

    def create_turn(self, turn_id: str, device_id: str, token_version: int, lease_deadline: datetime,
                    phase: str = "CURRENT"):
        self.conn.execute(
            """INSERT INTO speaking_turns (turn_id, room_id, device_id, token_version, lease_deadline, phase)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (turn_id, self.room_id, device_id, token_version, lease_deadline, phase),
        )

    def transition(self, expected_version: int, state: str, current_turn_id: str | None):
        result = self.conn.execute(
            """UPDATE rooms SET state = %s, current_turn_id = %s, room_version = room_version + 1
               WHERE room_id = %s AND room_version = %s RETURNING room_version""",
            (state, current_turn_id, self.room_id, expected_version),
        ).fetchone()
        if result is None:
            raise ValueError("Versão da sala desatualizada")
        return result[0]

    def enqueue(self, event_id: str, exchange: str, routing_key: str, payload: dict,
                *, audio_frame: tuple[str, int] | None = None):
        turn, seq = audio_frame or (None, None)
        self.conn.execute(
            """INSERT INTO outbox (event_id, room_id, exchange, routing_key, payload, audio_turn_id, audio_chunk_seq)
               VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            (event_id, self.room_id, exchange, routing_key, Jsonb(payload), turn, seq),
        )

    def _check_turn(self, turn_id: str):
        if self.conn.execute(
            "SELECT 1 FROM speaking_turns WHERE room_id = %s AND turn_id = %s",
            (self.room_id, turn_id),
        ).fetchone() is None:
            raise ValueError("Turno fora da sala")

    def save_frame(self, turn_id: str, chunk_seq: int, sample_offset: int, pcm: bytes) -> bool:
        self._check_turn(turn_id)
        metadata = sample_offset, len(pcm), sha256(pcm).hexdigest()
        inserted = self.conn.execute(
            """INSERT INTO audio_frames (turn_id, chunk_seq, sample_offset, byte_size, sha256, pcm)
               VALUES (%s, %s, %s, %s, %s, %s)
               ON CONFLICT (turn_id, chunk_seq) DO NOTHING""",
            (turn_id, chunk_seq, *metadata, pcm),
        ).rowcount
        if not inserted:
            previous = self.conn.execute(
                """SELECT sample_offset, byte_size, sha256 FROM audio_frames
                   WHERE turn_id = %s AND chunk_seq = %s""", (turn_id, chunk_seq)
            ).fetchone()
            if previous != metadata:
                raise ValueError("Frame diferente com a mesma sequência")
        return bool(inserted)

    def save_final_segment(self, turn_id: str, segment_id: str, start: int, end: int, text: str,
                           revision: int) -> bool:
        self._check_turn(turn_id)
        metadata = start, end, text, revision
        inserted = self.conn.execute(
            """INSERT INTO transcript_segments (turn_id, segment_id, start_offset, end_offset, text_final, revision)
               VALUES (%s, %s, %s, %s, %s, %s)
               ON CONFLICT (turn_id, segment_id) DO NOTHING""",
            (turn_id, segment_id, *metadata),
        ).rowcount
        if not inserted:
            previous = self.conn.execute(
                """SELECT start_offset, end_offset, text_final, revision FROM transcript_segments
                   WHERE turn_id = %s AND segment_id = %s""", (turn_id, segment_id)
            ).fetchone()
            if previous != metadata:
                raise ValueError("Segmento final diferente com o mesmo ID")
        return bool(inserted)


class Store:
    def __init__(self, dsn: str):
        self.dsn = dsn
        self._session = local()

    @contextmanager
    def session(self):
        """Keep one connection for a worker loop on this thread."""
        with psycopg.connect(self.dsn) as conn:
            self._session.connection = conn
            try:
                yield
            finally:
                del self._session.connection

    @contextmanager
    def connection(self):
        conn = getattr(self._session, "connection", None)
        if conn is None:
            with psycopg.connect(self.dsn) as ephemeral:
                yield ephemeral
        else:
            with conn.transaction():
                yield conn

    @staticmethod
    def insert_participant(conn, room_id: str, participant_id: str, device_id: str, profile: Profile | None):
        names = (profile.given_name, profile.family_name, profile.normalized_name) if profile else (None,) * 3
        conn.execute(
            """INSERT INTO participants (participant_id, room_id, given_name, family_name, normalized_name)
               VALUES (%s, %s, %s, %s, %s)""",
            (participant_id, room_id, *names),
        )
        conn.execute("INSERT INTO devices (device_id, room_id, participant_id) VALUES (%s, %s, %s)",
                     (device_id, room_id, participant_id))

    @staticmethod
    def insert_room(conn, room_id: str, coordinator_id: str, device_id: str, profile: Profile | None):
        conn.execute("INSERT INTO rooms (room_id, coordinator_participant_id) VALUES (%s, %s)",
                     (room_id, coordinator_id))
        Store.insert_participant(conn, room_id, coordinator_id, device_id, profile)

    def create_room(self, room_id: str, coordinator_id: str, device_id: str, profile: Profile):
        with self.connection() as conn:
            self.insert_room(conn, room_id, coordinator_id, device_id, profile)

    def add_participant(self, room_id: str, participant_id: str, device_id: str, profile: Profile):
        with self.connection() as conn:
            self.insert_participant(conn, room_id, participant_id, device_id, profile)

    def read_profile(self, participant_id: str) -> str | None:
        with self.connection() as conn:
            row = conn.execute("SELECT full_name FROM participants WHERE participant_id = %s",
                               (participant_id,)).fetchone()
        return row[0] if row else None

    def read_room(self, room_id: str):
        with self.connection() as conn:
            return conn.execute(
                "SELECT state, room_version, current_turn_id FROM rooms WHERE room_id = %s", (room_id,)
            ).fetchone()

    def apply_once(self, room_id: str, consumer: str, message_id: str, apply: Callable):
        """Serialize the effect and commit it with its inbox and outbox before returning."""
        with self.connection() as conn:
            if conn.execute("SELECT 1 FROM rooms WHERE room_id = %s FOR UPDATE", (room_id,)).fetchone() is None:
                raise ValueError("Sala desconhecida")
            inserted = conn.execute(
                """INSERT INTO inbox (consumer, message_id, room_id) VALUES (%s, %s, %s)
                   ON CONFLICT (consumer, message_id) DO NOTHING""",
                (consumer, message_id, room_id),
            ).rowcount
            if not inserted:
                previous = conn.execute("SELECT room_id FROM inbox WHERE consumer = %s AND message_id = %s",
                                        (consumer, message_id)).fetchone()
                if previous != (room_id,):
                    raise ValueError("ID de mensagem já utilizado em outra sala")
                return False, None
            return True, apply(RoomTransaction(conn, room_id))

    def publish_next(self, publish: Callable[[Event], None], retry_delay: float = 1, *,
                     room_id: str | None = None, exchange: str | None = None) -> bool:
        """The callback returns after broker confirm or raises. Retries keep the event ID."""
        error = None
        with self.connection() as conn:
            row = conn.execute(
                """SELECT event_id, room_id, exchange, routing_key, payload,
                          (SELECT f.pcm FROM audio_frames AS f
                           WHERE f.turn_id=pending.audio_turn_id AND f.chunk_seq=pending.audio_chunk_seq)
                   FROM outbox AS pending
                   WHERE published_at IS NULL AND next_attempt_at <= clock_timestamp()
                     AND (%s::text IS NULL OR room_id = %s) AND (%s::text IS NULL OR exchange = %s)
                     AND NOT EXISTS (
                         SELECT 1 FROM outbox AS earlier
                         WHERE earlier.room_id = pending.room_id AND earlier.sequence < pending.sequence
                           AND (%s::text IS NULL OR earlier.exchange = %s)
                           AND earlier.published_at IS NULL
                     )
                   ORDER BY sequence LIMIT 1 FOR UPDATE SKIP LOCKED""",
                (room_id, room_id, exchange, exchange, exchange, exchange),
            ).fetchone()
            if row is None:
                return False
            event = Event(*row)
            try:
                publish(event)
            except Exception as failure:
                error = failure
                conn.execute(
                    """UPDATE outbox SET attempts = attempts + 1,
                              next_attempt_at = clock_timestamp() + (%s * interval '1 second')
                       WHERE event_id = %s""",
                    (retry_delay, event.event_id),
                )
            else:
                conn.execute("UPDATE outbox SET attempts = attempts + 1, published_at = clock_timestamp() WHERE event_id = %s",
                             (event.event_id,))
        if error:
            raise error
        return True
