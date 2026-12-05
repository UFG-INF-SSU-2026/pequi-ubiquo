import json
import logging
import os
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from urllib.parse import urlsplit

import pika
import psycopg

from broker_client import open_connection, publisher
from tower_persistence.store import Store
from tower_multichannel.storage import apply_transcript, load_or_process

from .finalize import BUILD_ROUTE, RESULT_EXCHANGE
from .model import EvidenceError, LocalMinutes, ModelError, build_document
from .pdf import render_pdf
from .runtime import ManagedMinutes
from .storage import Minutes, artifact_root


class RoomMinutes:
    def __init__(self, room, repository, connection, model, *, executor=None, renderer=render_pdf):
        self.room = room
        self.repository = repository
        self.connection = connection
        self.model = model
        self.renderer = renderer
        self.executor = executor
        self.task = None
        self.retry_at = 0.
        self.reader = connection.channel()
        self.send = publisher(connection.channel())

    def _ack(self, tag, outcome):
        if outcome == "INVALID":
            self.reader.basic_nack(tag, requeue=False)
        else:
            self.reader.basic_ack(tag)

    def step(self):
        self.connection.process_data_events()
        changed = False
        if self.task is not None:
            tag, future = self.task
            if future.done():
                try:
                    self._ack(tag, future.result())
                except (psycopg.OperationalError, psycopg.InterfaceError):
                    self.reader.basic_nack(tag, requeue=True)
                    self.retry_at = time.monotonic() + 1
                self.task = None
                changed = True
        elif time.monotonic() >= self.retry_at:
            delivery, props, body = self.reader.basic_get("q.minutes.generate", auto_ack=False)
            if delivery is not None:
                data = None
                if delivery.routing_key == BUILD_ROUTE and props.content_type == "application/json" and len(body) <= 262144:
                    try:
                        data = json.loads(body)
                    except (ValueError, UnicodeError):
                        pass
                if not isinstance(data, dict) or props.message_id != data.get("message_id"):
                    self._ack(delivery.delivery_tag, "INVALID")
                elif self.executor:
                    self.task = delivery.delivery_tag, self.executor.submit(self.build, data)
                else:
                    self._ack(delivery.delivery_tag, self.build(data))
                changed = True
        for _ in range(8):
            if not self.repository.store.publish_next(
                lambda event: self.send(event.exchange, event.routing_key, json.dumps(event.payload).encode(), event.event_id),
                room_id=self.room, exchange=RESULT_EXCHANGE,
            ):
                break
            changed = True
        return changed

    def build(self, data):
        outcome, snapshot = self.repository.load(self.room, data)
        if outcome != "PENDING":
            return outcome
        references = snapshot["segments"]
        multichannel = snapshot["metadata"].get("multichannel", False)
        if multichannel:
            try:
                apply_transcript(snapshot, load_or_process(self.repository, snapshot))
            except (psycopg.OperationalError, psycopg.InterfaceError):
                raise
            except Exception as exc:
                logging.warning("Falha no processamento acústico da ata (%s)", type(exc).__name__)
                self.repository.finish(data, code="ACOUSTIC_ERROR")
                return "FAILED"
            references = [item for item in snapshot["segments"] if not item["low_confidence"]]
        try:
            losses = snapshot["metadata"]["losses"]
            if isinstance(self.model, ManagedMinutes):
                document = self.model.build(references, losses, multichannel=multichannel)
            else:
                model = partial(self.model, multichannel=True) if multichannel and isinstance(self.model, LocalMinutes) else self.model
                document = build_document(references, model, losses, multichannel=multichannel)
        except EvidenceError:
            self.repository.finish(data, code="EVIDENCE_REJECTED")
            return "FAILED"
        except ModelError:
            self.repository.finish(data, code="MODEL_ERROR")
            return "FAILED"
        try:
            self.repository.directory.mkdir(parents=True, exist_ok=True)
            staging = TemporaryDirectory(dir=self.repository.directory)
        except OSError:
            self.repository.finish(data, code="PDF_ERROR")
            return "FAILED"
        with staging:
            pdf = Path(staging.name) / "ata.pdf"
            try:
                self.renderer(pdf, snapshot, document)
                with pdf.open("r+b") as stream:
                    if stream.read(5) != b"%PDF-":
                        raise ValueError("PDF inválido")
                    os.fsync(stream.fileno())
            except Exception as exc:
                logging.warning("Falha de renderização da ata para job %s (%s)", data["job_id"], type(exc).__name__)
                self.repository.finish(data, code="PDF_ERROR")
                return "FAILED"
            try:
                self.repository.finish(data, document=document, pdf=pdf)
            except (OSError, ValueError):
                self.repository.finish(data, code="PDF_ERROR")
                return "FAILED"
        return "READY"


def serve(repository, endpoint, ca, files, model):
    from .retention import discard_expired

    rooms = {}
    retry = {}
    store = repository.store
    next_retention = 0
    with (psycopg.connect(store.dsn, autocommit=True) as db, store.session(),
          ThreadPoolExecutor(max_workers=1, thread_name_prefix="tower-minutes") as executor):
        if not db.execute("SELECT pg_try_advisory_lock(744356226)").fetchone()[0]:
            raise RuntimeError("Já existe um worker de atas neste banco")
        try:
            while True:
                if time.monotonic() >= next_retention:
                    try:
                        failures = discard_expired(repository)
                        if failures:
                            logging.warning("Ainda há %s PDFs expirados a remover.", failures)
                    except psycopg.Error:
                        logging.warning("Descarte das atas adiado. Nova tentativa em um minuto.")
                    next_retention = time.monotonic() + 60
                known = {row[0] for row in db.execute(
                    """SELECT f.room_id FROM room_finalizations f JOIN room_ingress i USING (room_id)
                       WHERE f.stage='BUILDING'""",
                )}
                for room in rooms.keys() - known:
                    _close(rooms.pop(room).connection)
                    retry.pop(room, None)
                changed = False
                for room in sorted(known):
                    if time.monotonic() < retry.get(room, 0):
                        continue
                    try:
                        if room not in rooms:
                            conn = open_connection(endpoint.hostname, endpoint.port or 5671, room, ca, files)
                            try:
                                rooms[room] = RoomMinutes(room, repository, conn, model, executor=executor)
                            except Exception:
                                _close(conn)
                                raise
                        changed |= rooms[room].step()
                    except (pika.exceptions.AMQPError, OSError):
                        failed = rooms.pop(room, None)
                        if failed:
                            _close(failed.connection)
                        retry[room] = time.monotonic() + 1
                        logging.warning("Broker da ata indisponível. Nova tentativa em 1 s.")
                if not changed:
                    time.sleep(.1)
        finally:
            for adapter in rooms.values():
                _close(adapter.connection)


def _close(connection):
    try:
        connection.close()
    except (pika.exceptions.AMQPError, OSError):
        pass


def main():
    logging.basicConfig()
    logging.getLogger("tower_multichannel.pipeline").setLevel(logging.INFO)
    logging.getLogger("tower_minutes.runtime").setLevel(logging.INFO)
    endpoint = urlsplit(os.environ["TOWER_AMQPS_URI"])
    if endpoint.scheme != "amqps" or not endpoint.hostname or endpoint.username or endpoint.password:
        raise ValueError("Configure uma origem AMQPS sem credenciais")
    files = (Path(os.environ["TOWER_MINUTES_CERT"]), Path(os.environ["TOWER_MINUTES_KEY"]))
    root = artifact_root()
    if checkpoint := os.environ.get("TOWER_MINUTES_GGUF"):
        model = ManagedMinutes(checkpoint, os.environ["TOWER_MINUTES_CPU_SERVER"],
                               os.environ.get("TOWER_MINUTES_GPU_SERVER"))
    else:
        model = LocalMinutes(os.environ.get("TOWER_MINUTES_MODEL_URL", "http://127.0.0.1:8080"))
    serve(Minutes(Store(os.environ["TOWER_DATABASE_URL"]), root), endpoint, Path(os.environ["TOWER_AMQP_CA"]), files, model)


if __name__ == "__main__":
    main()
