import json
import logging
import os
import time
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import pika
import psycopg

from broker_client import open_connection, publisher
from tower_persistence.store import Store
from tower_intent.commands import REQUEST_EXCHANGE, RESULT_ROUTE
from tower_minutes.finalize import BUILD_EXCHANGE
from tower_stt.relay import relay
from tower_stt.storage import LIVE_EXCHANGE, live_route

from . import audio, sensing
from .control import ROUTES, RoomControl
from .selection import SelectionPolicy


class RoomBroker:
    """One trusted queue per APK. The queue supplies identity and room."""

    def __init__(self, control, room_id, validator, orchestrator):
        self.control, self.room_id = control, room_id
        self.validator, self.orchestrator = validator, orchestrator
        self.reader = validator.channel()
        self.writer = publisher(orchestrator.channel())
        self.stt_reader = orchestrator.channel()
        self.audio_writer = publisher(validator.channel())
        self.telemetry_writer = publisher(validator.channel())
        self.next_tick = 0
        self.last_quality = None
        self.next_quality = 0

    def _poll(self, queue, device):
        method, properties, data = self.reader.basic_get(queue, auto_ack=False)
        if method is None:
            return False
        if method.routing_key == audio.ROUTE:
            headers = properties.headers
            result = "INVALID"
            if (properties.content_type == audio.CONTENT_TYPE and isinstance(headers, dict)
                    and properties.message_id == headers.get("message_id")):
                result = self.control.receive_audio(self.room_id, device, headers, data)
            if result in {"ADMITTED", "ALREADY_ADMITTED"}:
                self.reader.basic_ack(method.delivery_tag)
            else:
                self.reader.basic_nack(method.delivery_tag, requeue=False)
            return True
        if method.routing_key not in (ROUTES | {"sensing.ambient"}) or len(data) > 32_768:
            self.reader.basic_nack(method.delivery_tag, requeue=False)
            return True
        try:
            payload = json.loads(data)
        except (ValueError, UnicodeError):
            payload = None
        if not isinstance(payload, dict) or (properties.message_id and properties.message_id != payload.get("message_id")):
            self.reader.basic_nack(method.delivery_tag, requeue=False)
            return True
        if method.routing_key == "sensing.ambient":
            ambient = sensing.parse_ambient(self.room_id, device, payload, self.control.clock())
            if ambient is None or len(data) > 4096 or properties.content_type != "application/json":
                self.reader.basic_nack(method.delivery_tag, requeue=False)
            else:
                self.telemetry_writer("tower.telemetry.ex", method.routing_key, data, payload["message_id"], critical=False)
                self.reader.basic_ack(method.delivery_tag)
            return True
        result = self.control.receive(self.room_id, device, method.routing_key, payload)
        if result == "INVALID":
            self.reader.basic_nack(method.delivery_tag, requeue=False)
        else:
            self.reader.basic_ack(method.delivery_tag)
        return True

    def _publish_control(self, event):
        data = event.payload
        if data.get("command") == "CAPTURE_CLOCK":
            data = {**data, "clock_sent_utc": datetime.now(timezone.utc).isoformat()}
        self.writer(event.exchange, event.routing_key, json.dumps(data).encode(), event.event_id)

    def _publish_audio(self, event):
        if event.body is None:
            raise ValueError("Outbox de áudio sem PCM para publicar")
        self.audio_writer(event.exchange, event.routing_key, event.body, event.event_id,
                          content_type=audio.CONTENT_TYPE, headers=event.payload)

    def _poll_transcripts(self, queue):
        delivery, properties, data = self.stt_reader.basic_get(queue, auto_ack=False)
        if delivery is None:
            return False
        payload = None
        if len(data) <= 65536 and properties.content_type == "application/json":
            try:
                payload = json.loads(data)
            except (ValueError, UnicodeError):
                pass
        if isinstance(payload, dict) and properties.message_id == payload.get("message_id") and relay(
            self.control.store, self.room_id, delivery.routing_key, payload,
            lambda event: self.writer(LIVE_EXCHANGE, live_route(self.room_id), json.dumps(event).encode(),
                                      event["message_id"], critical=False),
        ):
            self.stt_reader.basic_ack(delivery.delivery_tag)
        else:
            self.stt_reader.basic_nack(delivery.delivery_tag, requeue=False)
        return True

    def _poll_auxiliary(self, queue):
        delivery, properties, data = self.stt_reader.basic_get(queue, auto_ack=False)
        if delivery is None:
            return False
        payload = None
        if len(data) <= 8192 and properties.content_type == "application/json":
            try:
                payload = json.loads(data)
            except (ValueError, UnicodeError):
                pass
        accepted = False
        if isinstance(payload, dict) and properties.message_id == payload.get("message_id"):
            if queue == "q.intent.results" and delivery.routing_key == RESULT_ROUTE:
                accepted = self.control.receive_intent(self.room_id, payload) != "INVALID"
            if queue == "q.minutes.results":
                accepted = self.control.receive_minutes(self.room_id, delivery.routing_key, payload) != "INVALID"
            if queue == "q.sensing.telemetry" and delivery.routing_key == "sensing.ambient":
                device = payload.get("device_id")
                accepted = isinstance(device, str) and self.control.receive_ambient(self.room_id, device, payload)
        if accepted:
            self.stt_reader.basic_ack(delivery.delivery_tag)
        else:
            self.stt_reader.basic_nack(delivery.delivery_tag, requeue=False)
        return True

    def _publish_quality(self, update):
        device, condition, count, turn, version, now = update
        status = (device, condition, count, turn, version)
        clock = time.monotonic()
        if not device or (status == self.last_quality and (condition == "OFF" or clock < self.next_quality)):
            return
        identifier = uuid4().hex
        data = {"schema_version": 2, "message_id": identifier, "room_id": self.room_id, "device_id": device,
                "command": "CAPTURE_QUALITY", "condition": condition, "turn_id": turn, "room_version": version,
                "observed_at": now.isoformat(), "timestamp_utc": now.isoformat(), "recent_passive_devices": count,
                "expires_at": (now + timedelta(seconds=4)).isoformat()}
        self.writer("tower.control.ex", f"room.{self.room_id}.device.{device}", json.dumps(data).encode(),
                    identifier, critical=False)
        self.last_quality, self.next_quality = status, clock + 2

    def step(self):
        self.validator.process_data_events()
        self.orchestrator.process_data_events()
        activity = False
        for member in self.control.snapshot(self.room_id)["members"]:
            device = member["device_id"]
            activity |= self._poll(f"q.ingress.ephemeral.{device}", device)
            activity |= self._poll(f"q.ingress.{device}", device)
        for queue in ("q.intent.results", "q.sensing.telemetry", "q.minutes.results"):
            for _ in range(16):
                if not self._poll_auxiliary(queue):
                    break
                activity = True
        if time.monotonic() >= self.next_tick:
            self._publish_quality(self.control.tick(self.room_id))
            self.next_tick = time.monotonic() + .5
        for queue in ("q.stt.results", "q.stt.partials"):
            for _ in range(8):
                if not self._poll_transcripts(queue):
                    break
                activity = True
        sources = {
            "tower.control.ex": self._publish_control,
            REQUEST_EXCHANGE: lambda event: self.writer(event.exchange, event.routing_key,
                                                         json.dumps(event.payload).encode(), event.event_id),
            BUILD_EXCHANGE: lambda event: self.writer(event.exchange, event.routing_key,
                                                       json.dumps(event.payload).encode(), event.event_id),
            LIVE_EXCHANGE: lambda event: self.writer(event.exchange, event.routing_key,
                                                      json.dumps(event.payload).encode(), event.event_id),
            audio.EXCHANGE: self._publish_audio,
        }
        for exchange, publish in sources.items():
            for _ in range(32):
                if not self.control.store.publish_next(publish, room_id=self.room_id, exchange=exchange):
                    break
                activity = True
        return activity


def control_rooms(conn):
    return {row[0] for row in conn.execute(
        """SELECT i.room_id FROM room_ingress i JOIN rooms r USING (room_id)
           WHERE EXISTS (
               SELECT 1 FROM ingress_enrollments e
               WHERE e.room_id=i.room_id AND e.broker_provisioned_at IS NOT NULL
           ) AND (
               r.state <> 'CLOSED' OR EXISTS (
                   SELECT 1 FROM ingress_enrollments e JOIN devices d USING (room_id,device_id)
                   WHERE e.room_id=i.room_id AND e.broker_provisioned_at IS NOT NULL
                     AND e.expires_at > clock_timestamp() AND d.revoked_at IS NULL
               ) OR EXISTS (
                   SELECT 1 FROM outbox o WHERE o.room_id=i.room_id AND o.published_at IS NULL
                     AND o.exchange IN ('tower.control.ex','tower.live.ex')
               )
           )""",
    )}


def serve(store, endpoint, ca, validator, orchestrator):
    policy = SelectionPolicy(
        margin_db=float(os.environ.get("TOWER_MIC_MARGIN_DB", "3")),
        windows=int(os.environ.get("TOWER_MIC_CONSECUTIVE_WINDOWS", "3")),
        dwell_seconds=float(os.environ.get("TOWER_MIC_MIN_DWELL_SECONDS", "5")),
        max_clipped_fraction=float(os.environ.get("TOWER_MIC_MAX_CLIPPED_FRACTION", "0.03")),
    )
    control = RoomControl(store, selection_policy=policy)
    rooms = {}
    next_connect = {}
    with psycopg.connect(store.dsn, autocommit=True) as lock, store.session(), ExitStack() as resources:
        if not lock.execute("SELECT pg_try_advisory_lock(744356224)").fetchone()[0]:
            raise RuntimeError("Já existe um orquestrador neste banco")
        for (room_id,) in lock.execute("SELECT room_id FROM rooms WHERE state IN ('ACTIVE','RECOVERING')"):
            control.recover(room_id)
        while True:
            activity = False
            known = control_rooms(lock)
            for room_id in rooms.keys() - known:
                rooms.pop(room_id)[0].close()
                next_connect.pop(room_id, None)
                control.monitors.pop(room_id, None)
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
                except (pika.exceptions.AMQPError, OSError, psycopg.OperationalError, psycopg.InterfaceError) as exc:
                    stale = rooms.pop(room_id, None)
                    if stale:
                        try:
                            stale[0].close()
                        except (pika.exceptions.AMQPError, OSError):
                            pass
                    next_connect[room_id] = time.monotonic() + 1
                    detail = exc if isinstance(exc, pika.exceptions.ChannelClosedByBroker) else type(exc).__name__
                    logging.warning("Controle da sala %s: %s. Nova tentativa em 1 s.", room_id, detail)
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
