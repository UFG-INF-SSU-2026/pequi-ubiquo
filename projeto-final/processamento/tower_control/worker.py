import json
import logging
import os
import time
from contextlib import ExitStack
from pathlib import Path
from urllib.parse import urlsplit

import pika
import psycopg

from broker_client import open_connection, publisher
from tower_persistence.store import Store

from .control import ROUTES, RoomControl


class RoomBroker:
    """One trusted queue per APK. The queue supplies identity and room."""

    def __init__(self, control, room_id, validator, orchestrator):
        self.control, self.room_id = control, room_id
        self.validator, self.orchestrator = validator, orchestrator
        self.reader = validator.channel()
        self.writer = publisher(orchestrator.channel())
        self.next_tick = 0

    def _poll(self, queue, device):
        method, properties, data = self.reader.basic_get(queue, auto_ack=False)
        if method is None:
            return False
        if method.routing_key not in ROUTES or len(data) > 32_768:
            self.reader.basic_nack(method.delivery_tag, requeue=False)
            return True
        try:
            payload = json.loads(data)
        except (ValueError, UnicodeError):
            payload = None
        if not isinstance(payload, dict) or (properties.message_id and properties.message_id != payload.get("message_id")):
            self.reader.basic_nack(method.delivery_tag, requeue=False)
            return True
        result = self.control.receive(self.room_id, device, method.routing_key, payload)
        if result == "INVALID":
            self.reader.basic_nack(method.delivery_tag, requeue=False)
        else:
            self.reader.basic_ack(method.delivery_tag)
        return True

    def step(self):
        self.validator.process_data_events()
        self.orchestrator.process_data_events()
        activity = False
        for member in self.control.snapshot(self.room_id)["members"]:
            device = member["device_id"]
            activity |= self._poll(f"q.ingress.ephemeral.{device}", device)
            activity |= self._poll(f"q.ingress.{device}", device)
        if time.monotonic() >= self.next_tick:
            self.control.tick(self.room_id)
            self.next_tick = time.monotonic() + .5
        for _ in range(32):
            if not self.control.store.publish_next(
                lambda event: self.writer(event.exchange, event.routing_key,
                                          json.dumps(event.payload).encode(), event.event_id),
                room_id=self.room_id, exchange="tower.control.ex",
            ):
                break
            activity = True
        return activity


def serve(store, endpoint, ca, validator, orchestrator):
    control = RoomControl(store)
    rooms = {}
    next_connect = {}
    with psycopg.connect(store.dsn, autocommit=True) as lock, ExitStack() as resources:
        if not lock.execute("SELECT pg_try_advisory_lock(744356224)").fetchone()[0]:
            raise RuntimeError("Já existe um orquestrador neste banco")
        for (room_id,) in lock.execute("SELECT room_id FROM rooms WHERE state IN ('ACTIVE','RECOVERING')"):
            control.recover(room_id)
        while True:
            activity = False
            known = {row[0] for row in lock.execute(
                """SELECT i.room_id FROM room_ingress i JOIN rooms r USING (room_id)
                   WHERE r.state <> 'CLOSED'""",
            )}
            for room_id in rooms.keys() - known:
                rooms.pop(room_id)[0].close()
                next_connect.pop(room_id, None)
            for room_id in known:
                if time.monotonic() < next_connect.get(room_id, 0):
                    continue
                try:
                    if room_id not in rooms:
                        with ExitStack() as opened:
                            clients = [
                                opened.enter_context(open_connection(endpoint.hostname, endpoint.port or 5671,
                                                                     room_id, ca, certificate))
                                for certificate in (validator, orchestrator)
                            ]
                            adapter = RoomBroker(control, room_id, *clients)
                            cleanup = opened.pop_all()
                            resources.callback(cleanup.close)
                            rooms[room_id] = cleanup, adapter
                    activity |= rooms[room_id][1].step()
                except (pika.exceptions.AMQPError, OSError):
                    stale = rooms.pop(room_id, None)
                    if stale:
                        try:
                            stale[0].close()
                        except (pika.exceptions.AMQPError, OSError):
                            pass
                    next_connect[room_id] = time.monotonic() + 1
                    logging.warning("Conexão AMQPS do controle indisponível. Nova tentativa em 1 s.")
            if not activity:
                time.sleep(.1)


def main():
    endpoint = urlsplit(os.environ["TOWER_AMQPS_URI"])
    if endpoint.scheme != "amqps" or not endpoint.hostname or endpoint.username or endpoint.password:
        raise ValueError("Configure uma origem AMQPS sem credenciais")
    validator = (Path(os.environ["TOWER_VALIDATOR_CERT"]), Path(os.environ["TOWER_VALIDATOR_KEY"]))
    orchestrator = (Path(os.environ["TOWER_ORCHESTRATOR_CERT"]), Path(os.environ["TOWER_ORCHESTRATOR_KEY"]))
    serve(Store(os.environ["TOWER_DATABASE_URL"]), endpoint, Path(os.environ["TOWER_AMQP_CA"]),
          validator, orchestrator)


if __name__ == "__main__":
    main()
