from contextlib import closing, nullcontext
import json
import logging
import os
import time
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit

import pika
import psycopg

from broker_client import open_connection, publisher
from tower_control.audio import CONTENT_TYPE
from tower_control.sensing import pcm_dbfs
from tower_persistence.store import Store

from .incremental import CADENCE, FIRST_WINDOW, MAX_WINDOW, RATE, Word, advance
from .model import LocalWhisper
from .qwen import QwenASR
from .storage import EXCHANGE, PARTIAL_ROUTE, Transcripts


LOGGER = logging.getLogger(__name__)
FINAL_BLOCK = 6 * RATE


class RoomSTT:
    def __init__(self, store, room, connection, decoder, *, final_only=False):
        self.room = room
        self.repo = Transcripts(store)
        self.connection = connection
        self.decoder = decoder
        self.final_only = final_only
        self.reader = connection.channel()
        self.publish = publisher(connection.channel())
        self.previous = {}

    def _consume_hints(self):
        backlog = 0
        for _ in range(32):
            delivery, properties, pcm = self.reader.basic_get("q.audio.chunks", auto_ack=False)
            if delivery is None:
                break
            backlog = max(backlog, delivery.message_count)
            headers = properties.headers or {}
            if (delivery.routing_key == "audio.frame" and properties.content_type == CONTENT_TYPE
                    and properties.message_id == headers.get("message_id") and headers.get("room_id") == self.room
                    and sha256(pcm).hexdigest() == headers.get("sha256")):
                # The immutable PostgreSQL frame is the recoverable input. Delivery only wakes the consumer.
                self.reader.basic_ack(delivery.delivery_tag)
            else:
                self.reader.basic_nack(delivery.delivery_tag, requeue=False)
        return backlog

    def _send(self, exchange, route, data, *, critical=True):
        self.publish(exchange, route, json.dumps(data).encode("utf-8"), data["message_id"], critical=critical)

    def step(self):
        self.connection.process_data_events()
        queue_depth = self._consume_hints()
        rows = self.repo.turns(self.room, final_only=self.final_only)
        active = {row["turn_id"] for row in rows}
        for turn_id in self.previous.keys() - active:
            del self.previous[turn_id]
        changed = False
        for turn in rows:
            changed |= self._final_block(turn) if self.final_only else self._step_turn(turn, queue_depth)
        for _ in range(32):
            if not self.repo.store.publish_next(
                lambda event: self._send(event.exchange, event.routing_key, event.payload),
                room_id=self.room, exchange=EXCHANGE,
            ):
                break
            changed = True
        return changed

    def _final_block(self, turn):
        cursor = turn["cursor"]
        window = self.repo.window(turn, block_samples=FINAL_BLOCK)
        if window.drained or window.next_cursor is not None:
            return self.repo.commit(turn, window.next_cursor or cursor, (), (), window)[0]
        if not window.pcm or (window.end - cursor < FINAL_BLOCK and not window.sealed):
            return False
        text = self.decoder(window.pcm).strip()
        words = (Word(cursor, window.end, text),) if text else ()
        return self.repo.commit(turn, window.end, words, (), window)[0]

    def _step_turn(self, turn, queue_depth):
        key, cursor = turn["turn_id"], turn["cursor"]
        window = self.repo.window(turn)
        if window.drained or window.next_cursor is not None:
            self.previous.pop(key, None)
            return self.repo.commit(turn, window.next_cursor or cursor, (), (), window)[0]
        if not window.pcm:
            return False
        previous_cursor, previous_end, previous, retried = self.previous.get(key, (cursor, 0, None, False))
        if previous_cursor != cursor:
            previous_end, previous, retried = 0, None, False
        available = window.end - cursor
        # A closed turn cannot grow. Commit each full window so the drain can reach the final cut.
        sealed = window.sealed or (turn["phase"] == "DRAINING" and available >= MAX_WINDOW)
        repeated_at_limit = available >= MAX_WINDOW and previous_end == window.end and not retried
        # When recovering, allow a short first window only at an explicit cut/boundary.
        if not sealed and not repeated_at_limit and (
            (previous is None and available < FIRST_WINDOW) or window.end < previous_end + CADENCE
        ):
            return False
        began = time.perf_counter()
        waited_ms = (datetime.now(timezone.utc) - window.last_arrival).total_seconds() * 1000
        words = tuple(
            Word(max(cursor, window.start + word.start), min(window.end, window.start + word.end), word.text)
            for word in self.decoder(window.pcm)
            if window.start + word.start < window.end and window.start + word.end > cursor
            and (window.start + word.start >= cursor or window.start + (word.start + word.end) // 2 >= cursor)
        )
        words = tuple(word for word in words if word.start < word.end)
        infer_ms = (time.perf_counter() - began) * 1000
        stable, remaining, next_cursor = advance(cursor, previous, words, window.end,
                                                 previous_end=previous_end, sealed=sealed)
        tail_samples = RATE
        tail = window.pcm[-2 * tail_samples:]
        speech_end = words[-1].end if words else cursor
        boundary = (turn["phase"] == "CURRENT" and not remaining and window.end - speech_end >= tail_samples
                    and len(tail) == 2 * tail_samples and pcm_dbfs(tail) <= -42)
        applied, partial = self.repo.commit(turn, next_cursor, stable, remaining, window,
                                            clear=bool(previous and not words and not sealed),
                                            voice_boundary=boundary)
        if not applied:
            return False
        self.previous[key] = (next_cursor, window.end, remaining, repeated_at_limit)
        publish_start = time.perf_counter()
        if partial:
            self._send(EXCHANGE, PARTIAL_ROUTE, partial, critical=False)
        LOGGER.info("stt_window room=%s turn=%s source_end_ms=%s window_ms=%s wait_ms=%.1f infer_ms=%.1f "
                    "publish_ms=%.1f unsettled_ms=%s broker_backlog=%s partial=%s",
                    self.room, key, window.end * 1000 // RATE, len(window.pcm) * 500 // RATE, waited_ms, infer_ms,
                    (time.perf_counter() - publish_start) * 1000,
                    (window.end - next_cursor) * 1000 // RATE, queue_depth, bool(partial and partial["text"]))
        return True


def serve(store, endpoint, ca, certificate, decoder, *, final_only=False):
    connections = {}
    retry = {}
    with psycopg.connect(store.dsn, autocommit=True) as lock, store.session():
        if not lock.execute("SELECT pg_try_advisory_lock(744356225)").fetchone()[0]:
            raise RuntimeError("Já existe um worker STT neste banco")
        try:
            while True:
                activity = False
                known = {row[0] for row in lock.execute(
                    """SELECT i.room_id FROM room_ingress i JOIN rooms r USING (room_id)
                       WHERE r.state <> 'CLOSED'""",
                )}
                for room in connections.keys() - known:
                    _close(connections.pop(room))
                    retry.pop(room, None)
                for room in sorted(known):
                    if time.monotonic() < retry.get(room, 0):
                        continue
                    try:
                        if room not in connections:
                            conn = open_connection(endpoint.hostname, endpoint.port or 5671, room, ca, certificate)
                            try:
                                connections[room] = RoomSTT(store, room, conn, decoder, final_only=final_only)
                            except Exception:
                                conn.close()
                                raise
                        activity |= connections[room].step()
                    except (pika.exceptions.AMQPError, OSError):
                        failed = connections.pop(room, None)
                        if failed:
                            _close(failed)
                        retry[room] = time.monotonic() + 1
                        LOGGER.warning("Broker do STT indisponível. Nova tentativa em 1 s.")
                if not activity:
                    time.sleep(.1)
        finally:
            for adapter in connections.values():
                _close(adapter)


def _close(adapter):
    try:
        adapter.connection.close()
    except (pika.exceptions.AMQPError, OSError):
        pass


def main():
    logging.basicConfig(level=logging.INFO)
    endpoint = urlsplit(os.environ["TOWER_AMQPS_URI"])
    if endpoint.scheme != "amqps" or not endpoint.hostname or endpoint.username or endpoint.password:
        raise ValueError("Configure uma origem AMQPS sem credenciais")
    device = os.environ.get("TOWER_STT_DEVICE", "cuda")
    qwen = os.environ.get("TOWER_ASR_MODEL_PATH")
    certificate = (Path(os.environ["TOWER_STT_CERT"]), Path(os.environ["TOWER_STT_KEY"]))
    ready_file = os.environ.get("TOWER_STT_READY_FILE")
    started = time.perf_counter()
    runtime = (closing(QwenASR(os.environ["TOWER_ASR_PYTHON"], qwen, device)) if qwen
               else nullcontext(LocalWhisper(os.environ["TOWER_STT_MODEL_PATH"], device)))
    with runtime as decoder:
        decoder.warmup()
        LOGGER.info("stt_ready engine=%s elapsed_ms=%.1f", "qwen3-asr" if qwen else "whisper",
                    (time.perf_counter() - started) * 1000)
        if ready_file:
            Path(ready_file).touch(exist_ok=False)
        serve(Store(os.environ["TOWER_DATABASE_URL"]), endpoint, Path(os.environ["TOWER_AMQP_CA"]), certificate,
              decoder, final_only=bool(qwen))


if __name__ == "__main__":
    main()
