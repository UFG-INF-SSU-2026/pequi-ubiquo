import base64
import importlib.metadata
import json
import os
import shutil
import secrets
import ssl
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, ExitStack
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from http.client import HTTPConnection, HTTPSConnection
from pathlib import Path
from queue import Queue
from threading import Event, Thread
from unittest.mock import patch
from uuid import uuid4

import pika
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

from broker_client import open_connection, publisher
from certificate_fixture import client_csr, server_credential, test_authority
from postgres_fixture import PostgresFixture, docker
from tower_control.control import RoomControl
from tower_control.worker import RoomBroker, control_rooms
from tower_intent.worker import RoomIntent
from tower_intent.rules import classify
from tower_minutes.history import History
from tower_minutes.storage import Minutes, digest
from tower_minutes.web import catalog_server
from tower_minutes.worker import RoomMinutes
from tower_stt.incremental import Word
from tower_stt.model import LocalWhisper
from tower_stt.worker import RoomSTT
from tower_persistence.store import Store
from tower_ingress.credentials import fingerprint_pem, pem
from tower_ingress.httpd import BrokerControl, IngressServer
from tower_ingress.service import Ingress
import ta09_metrics

BROKER = Path(__file__).resolve().parents[2] / "broker"
sys.path.insert(0, str(BROKER))
from admin_server import AdminServer, RabbitAdmin  # noqa: E402


class IngressTransportTests(PostgresFixture):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        temp = tempfile.TemporaryDirectory(prefix="tower-ta05-")
        cls.addClassCleanup(temp.cleanup)
        cls.directory = Path(temp.name)
        cls.ca = cls.directory / "ca.crt"
        authority = test_authority()
        cls.authority = authority
        cls.ca.write_text(pem(authority.certificate), encoding="ascii")
        server_cert, server_key = cls.write_credential("server", *server_credential(authority))
        admin_key = ec.generate_private_key(ec.SECP256R1())
        admin_cert, admin_keyfile = cls.write_credential(
            "admin", authority.issue("processing-admin-test", admin_key.public_key(), datetime.now(timezone.utc)),
            admin_key,
        )
        broker_certs = cls.directory / "broker"
        broker_certs.mkdir()
        for source in (cls.ca, server_cert, server_key):
            shutil.copyfile(source, broker_certs / source.name)
        cls.compose = ("compose", "-p", "tower-ta05-" + uuid4().hex, "--env-file",
                       str(cls.directory / "compose.env"), "-f", str(BROKER / "compose.yaml"))
        (cls.directory / "compose.env").write_text(
            "TOWER_AMQPS_BIND=127.0.0.1\nTOWER_AMQPS_PORT=0\nTOWER_BROKER_CERT_DIR=" +
            broker_certs.as_posix() + "\n", encoding="utf-8",
        )
        cls.addClassCleanup(docker, *cls.compose, "down", "--volumes", "--remove-orphans")
        docker(*cls.compose, "up", "-d", "--wait", "--wait-timeout", "60")
        cls.broker_port = int(docker(*cls.compose, "port", "rabbitmq", "5671").rsplit(":", 1)[1])

        def server_tls(verify_mode):
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(server_cert, server_key)
            context.load_verify_locations(cafile=str(cls.ca))
            context.verify_mode = verify_mode
            return context

        actual_admin = RabbitAdmin(compose=("docker", *cls.compose))
        admin = AdminServer(("127.0.0.1", 0), server_tls(ssl.CERT_REQUIRED),
                            fingerprint_pem(admin_cert.read_text(encoding="ascii")), actual_admin)
        cls.start_server(admin)
        cls.admin_url = f"https://127.0.0.1:{admin.server_port}"
        provisioner = BrokerControl(cls.admin_url, str(cls.ca), str(admin_cert), str(admin_keyfile))
        cls.service = Ingress(cls.dsn, secrets.token_bytes(32), authority, provisioner,
                              f"amqps://127.0.0.1:{cls.broker_port}")
        ingress = IngressServer(("127.0.0.1", 0), server_tls(ssl.CERT_OPTIONAL), cls.service)
        cls.start_server(ingress)
        cls.https_port = ingress.server_port

    @classmethod
    def start_server(cls, server):
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        cls.addClassCleanup(server.server_close)
        cls.addClassCleanup(server.shutdown)

    @classmethod
    def write_credential(cls, name, cert, key):
        cert_path = cls.directory / f"{name}.crt"
        key_path = cls.directory / f"{name}.key"
        cert_path.write_text(pem(cert), encoding="ascii")
        key_path.write_bytes(key.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption(),
        ))
        return cert_path, key_path

    def request(self, path, body, credential=None, request_id=None, port=None):
        context = ssl.create_default_context(cafile=str(self.ca))
        if credential:
            context.load_cert_chain(*credential)
        headers = {"Content-Type": "application/json"}
        if request_id:
            headers["Idempotency-Key"] = request_id
        with closing(HTTPSConnection("127.0.0.1", port or self.https_port, context=context, timeout=35)) as connection:
            connection.request("POST", path, json.dumps(body), headers)
            with connection.getresponse() as response:
                raw = response.read()
                return response.status, json.loads(raw) if response.headers.get_content_type() == "application/json" else {}

    def install_issued(self, name, body, key):
        from cryptography import x509
        cert = x509.load_pem_x509_certificate(body["client_certificate_pem"].encode("ascii"))
        self.assertEqual(cert.public_key(), key.public_key())
        return self.write_credential(name, cert, key)

    def stt_room(self, stack, *, intents=False, defer_stt=False, minutes=False):
        key = ec.generate_private_key(ec.SECP256R1())
        given, family = ("Carlos", "Oliveira") if intents else ("Maria Eduarda", "Costa")
        profile = {"given_name": given, "family_name": family,
                   "csr_pem": client_csr(key), "capture_notice_acknowledged": True}
        code = self.service.new_pairing_code()
        status, paired = self.request("/v2/coordinator/pairing/redeem", {**profile, "pairing_code": code})
        self.assertEqual(status, 201, paired.get("code"))
        status, room = self.request("/v2/rooms", profile, self.install_issued("stt-pair", paired, key),
                                    request_id=uuid4().hex)
        self.assertEqual(status, 201, room.get("code"))

        def connect(files):
            return stack.enter_context(open_connection("127.0.0.1", self.broker_port, room["vhost"], self.ca, files))

        roles = {}
        service_roles = ["validator", "orchestrator", "stt"]
        if intents:
            service_roles.append("intent")
        if minutes:
            service_roles.append("minutes")
        for role in service_roles:
            private = ec.generate_private_key(ec.SECP256R1())
            cert = self.authority.issue(f"tower-svc-{role}", private.public_key(), datetime.now(timezone.utc))
            files = self.write_credential(f"stt-{role}", cert, private)
            roles[role] = files if role == "stt" and defer_stt else connect(files)
        coord = connect(self.install_issued("stt-speaker", room, key))
        return room, roles, coord

    def minutes_environment(self, stack):
        room, roles, coord = self.stt_room(stack, minutes=True)
        member, participant = self.acoustic_member(stack, room, "Ana", "Costa")
        store = Store(self.dsn)
        stack.enter_context(store.session())
        folder = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="tower-ta12-")))
        return room, roles, coord, member, participant, store, folder

    @staticmethod
    def minutes_model(items):
        choices = {"summary": [], "topics": [], "decisions": [], "action_items": []}
        for item in items:
            entry = {"evidence": item["evidence"], "quote": item["text"]}
            choices["summary"].append(entry)
            if "Decidimos" in item["text"]:
                choices["decisions"].append(entry)
            if "sexta-feira" in item["text"]:
                choices["action_items"].append({**entry, "owner": "Ana Costa", "due": "sexta-feira"})
        return choices

    @staticmethod
    def minutes_pump(adapter, stt, minutes, steps=8):
        for _ in range(steps):
            adapter.next_tick = 0
            adapter.step()
            stt.step()
            minutes.step()

    def test_minutes_wait_for_all_drains_and_retry_the_same_snapshot(self):
        from pypdf import PdfReader

        with ExitStack() as stack:
            room, roles, coord, member, participant, store, folder = self.minutes_environment(stack)
            participants = [(member, participant),
                            self.acoustic_member(stack, room, "Bruno", "Lima"),
                            self.acoustic_member(stack, room, "Clara", "Souza")]
            clients = [(room, coord), *participants]
            self.assertEqual(len({client["device_id"] for client, _ in clients}), 4)
            for client, _ in participants:
                self.assertNotIn("history_key", client)
            room_id = room["room_id"]
            control = RoomControl(store)
            adapter = RoomBroker(control, room_id, roles["validator"], roles["orchestrator"])
            render_dir = folder / "artefatos"
            repository = Minutes(store, render_dir)

            def broken(*args):
                raise OSError("caminho interno do renderizador")

            worker = RoomMinutes(room_id, repository, roles["minutes"], self.minutes_model, renderer=broken)
            decoder = lambda pcm: (Word(0, 4000, "Decidimos publicar o manual." if pcm[0] == 1
                                       else "Ana Costa revisará o manual até sexta-feira."),)
            stt = RoomSTT(store, room_id, roles["stt"], decoder)
            send = publisher(coord.channel())
            self.stt_action(control, member, "device.heartbeat", session_id="transcript-listener", available=True)
            turn, session = self.stt_start(control, room)
            self.stt_frame(send, room, turn, session, 0, b"\1\0" * 8000)
            adapter.step()
            self.stt_stop(control, room, 0, 0, "PAUSE")
            turn, session = self.stt_start(control, room, "RESUME")
            self.stt_frame(send, room, turn, session, 0, b"\2\0" * 8000)
            adapter.step()
            self.stt_action(control, room, "room.command", action="END",
                            expected_room_version=control.snapshot(room_id)["room_version"])
            control.tick(room_id)
            with store.connection() as conn:
                self.assertEqual(conn.execute("SELECT stage,snapshot_id FROM room_finalizations WHERE room_id=%s",
                                              (room_id,)).fetchone(), ("DRAINING", None))
            revocation = control.snapshot(room_id)["turn"]
            self.stt_action(control, room, "device.ack", ack="ACK_REVOKED", turn_id=turn["turn_id"],
                            token_version=turn["token_version"], correlation_id=revocation["revoke_message_id"],
                            last_attempted_chunk_seq=0, last_produced_chunk_seq=1)
            self.stt_frame(send, room, turn, session, 1, b"\2\0" * 1000)
            adapter.step()
            stt.step()
            control.tick(room_id)
            self.assertFalse(worker.step())
            self.assertFalse(any(row["room_id"] == room_id for row in repository.available()))
            self.minutes_pump(adapter, stt, worker)
            self.assertEqual(control.snapshot(room_id)["state"], "FINALIZATION_FAILED")
            with store.connection() as conn:
                original, previous_job, failure = conn.execute(
                    "SELECT snapshot_id,job_id,error_code FROM room_finalizations WHERE room_id=%s", (room_id,),
                ).fetchone()
                self.assertEqual(failure, "PDF_ERROR")
                self.assertEqual(conn.execute("SELECT count(*) FROM snapshot_segments WHERE snapshot_id=%s",
                                              (original,)).fetchone()[0], 2)
                self.assertEqual(conn.execute("SELECT phase FROM speaking_turns WHERE room_id=%s ORDER BY token_version",
                                              (room_id,)).fetchall(), [("CLOSED",), ("CLOSED",)])
            self.assertFalse(any(row["room_id"] == room_id for row in repository.available()))
            for target, expected in ((member, "REJECTED"), (room, "ACCEPTED")):
                self.assertEqual(control.receive(room_id, target["device_id"], "room.command", {
                    "schema_version": 2, "room_id": room_id, "message_id": uuid4().hex,
                    "action": "RETRY_MINUTES", "expected_room_version": control.snapshot(room_id)["room_version"],
                }), expected)
            refreshed = Minutes(Store(self.dsn), render_dir)

            def model_with_unverified_citation(items):
                choices = self.minutes_model(items)
                choices["decisions"].append({"evidence": items[0]["evidence"], "quote": "Contratar outro fornecedor."})
                return choices

            self.minutes_pump(adapter, stt, RoomMinutes(room_id, refreshed, roles["minutes"], model_with_unverified_citation))
            self.assertEqual(control.snapshot(room_id)["state"], "CLOSED")
            with store.connection() as conn:
                result = conn.execute("SELECT snapshot_id,job_id,stage FROM room_finalizations WHERE room_id=%s",
                                      (room_id,)).fetchone()
                self.assertEqual((result[0], result[2]), (original, "READY"))
                self.assertNotEqual(result[1], previous_job)
                self.assertEqual(conn.execute("SELECT count(*) FROM minutes_versions WHERE snapshot_id=%s",
                                              (original,)).fetchone()[0], 1)
            row = refreshed.available(original, 1)[0]
            destination = folder / "ata-salva.pdf"
            self.assertEqual(refreshed.save(original, 1, destination), row["sha256"])
            self.assertEqual(digest(destination), row["sha256"])
            with catalog_server(refreshed, ("127.0.0.1", 0)) as catalog:
                thread = Thread(target=catalog.serve_forever, daemon=True)
                thread.start()
                try:
                    with closing(HTTPConnection("127.0.0.1", catalog.server_port, timeout=5)) as connection:
                        connection.request("GET", "/favicon.ico")
                        with connection.getresponse() as response:
                            self.assertEqual(response.status, 204)
                            self.assertEqual(response.read(), b"")
                    for path, content, disposition in (
                        ("/", "text/html", None),
                        (f"/ver/{original}/1.pdf", "application/pdf", "inline"),
                        (f"/baixar/{original}/1.pdf", "application/pdf", "attachment"),
                    ):
                        with closing(HTTPConnection("127.0.0.1", catalog.server_port, timeout=5)) as connection:
                            connection.request("GET", path)
                            with connection.getresponse() as response:
                                self.assertEqual(response.status, 200)
                                self.assertEqual(response.headers.get_content_type(), content)
                                body = response.read()
                                if disposition:
                                    self.assertTrue(response.headers["Content-Disposition"].startswith(disposition))
                                    self.assertEqual(sha256(body).hexdigest(), row["sha256"])
                                else:
                                    self.assertIn(f"/baixar/{original}/1.pdf".encode(), body)
                finally:
                    catalog.shutdown()
                    thread.join(timeout=5)
            pdf = PdfReader(destination)
            extracted = " ".join(" ".join(page.extract_text().split()) for page in pdf.pages)
            for expected in ("Versão beta", "intervalos sem áudio ou trechos inaudíveis",
                             "Decidimos publicar o manual", "Ana Costa", "sexta-feira", "E0002"):
                self.assertIn(expected, extracted)
            self.assertNotIn("A síntese omitiu conteúdo", extracted)
            self.assertNotIn("Contratar outro fornecedor", extracted)
            self.assertEqual(list(pdf.attachments), [])
            for client, connection in clients:
                with self.subTest(device=client["device_id"]):
                    ready = [item for item in self.poll_control(client, connection)
                             if item.get("command") == "MINUTES_STATUS" and item["status"] == "READY"]
                    self.assertEqual(len(ready), 1)
                    self.assertEqual(ready[0]["device_id"], client["device_id"])
                    self.assertTrue(ready[0]["complete"])
                    fields = {"schema_version", "message_id", "room_id", "timestamp_utc",
                              "room_version", "device_id", "command", "status", "complete"}
                    if client is room:
                        fields.add("reason")
                        self.assertIsNone(ready[0]["reason"])
                    self.assertEqual(set(ready[0]), fields)
            history = History(refreshed, self.service.secret)
            export = folder / "ata-historico.pdf"
            self.assertEqual(history.save(room["history_key"], original, 1, export), row["sha256"])
            self.assertEqual(digest(export), row["sha256"])
            room_identity = (self.directory / "stt-speaker.crt", self.directory / "stt-speaker.key")
            status, denied = self.request(f"/v2/rooms/{room_id}/minutes", {}, room_identity)
            self.assertEqual((status, denied["code"]), (404, "ROUTE_UNKNOWN"))
            output = os.environ.get("TOWER_MINUTES_SAMPLE_DIR")
            if output:
                refreshed.save(original, 1, Path(output).resolve() / "ta12-ata-completa.pdf")
            (render_dir / row["local_path"]).write_bytes(b"%PDF- alterado pela fixture")
            rejected = folder / "pdf-recusado.pdf"
            with self.assertRaisesRegex(ValueError, "diverge do hash"):
                refreshed.save(original, 1, rejected)
            self.assertFalse(rejected.exists())

    def test_minutes_require_coordinator_approval_for_a_partial_pdf(self):
        from pypdf import PdfReader

        with ExitStack() as stack:
            room, roles, coord, member, participant, store, folder = self.minutes_environment(stack)
            room_id = room["room_id"]
            now = datetime.now(timezone.utc)
            control = RoomControl(store, lambda: now)
            adapter = RoomBroker(control, room_id, roles["validator"], roles["orchestrator"])
            repository = Minutes(store, folder / "artefatos")
            minutes = RoomMinutes(room_id, repository, roles["minutes"], self.minutes_model)
            stt = RoomSTT(store, room_id, roles["stt"], lambda pcm: (Word(0, 4000, "Decidimos publicar o manual."),))
            send = publisher(coord.channel())
            turn, session = self.stt_start(control, room)
            for seq in (0, 2):
                self.stt_frame(send, room, turn, session, seq, bytes(16000))
                adapter.step()
            self.stt_stop(control, room, 2, 2)
            now += timedelta(seconds=13)
            self.minutes_pump(adapter, stt, minutes, 3)
            self.assertEqual(control.snapshot(room_id)["state"], "FINALIZING")
            self.assertIn("DRAIN_WAIT", [item.get("reason") for item in self.poll_control(room, coord)])
            now += timedelta(seconds=18)
            self.minutes_pump(adapter, stt, minutes)
            self.assertEqual(control.snapshot(room_id)["state"], "FINALIZATION_FAILED")
            self.assertFalse(any(row["room_id"] == room_id for row in repository.available()))
            for target, expected in ((member, "REJECTED"), (room, "ACCEPTED")):
                self.assertEqual(control.receive(room_id, target["device_id"], "room.command", {
                    "schema_version": 2, "room_id": room_id, "message_id": uuid4().hex,
                    "action": "AUTHORIZE_PARTIAL_MINUTES", "expected_room_version": control.snapshot(room_id)["room_version"],
                }), expected)
            losses = [item for item in self.poll_control(room, coord) if item.get("status") == "LOSS"]
            self.assertEqual(losses[0]["losses"], [{"turn": 1, "first_seq": 1, "last_seq": 1, "cause": "REVOKE_CUT"}])
            self.assertFalse(any("losses" in item for item in self.poll_control(member, participant)))
            self.minutes_pump(adapter, stt, minutes)
            self.assertEqual(control.snapshot(room_id)["state"], "CLOSED")
            record = next(row for row in repository.available() if row["room_id"] == room_id)
            self.assertFalse(record["complete"])
            self.assertEqual(record["metadata"]["partial_authorization"]["device_id"], room["device_id"])
            self.assertTrue(any(loss.get("first_seq") == loss.get("last_seq") == 1
                                for loss in record["metadata"]["losses"]))
            destination = folder / "ata-parcial.pdf"
            repository.save(record["snapshot_id"], 1, destination)
            text = " ".join(" ".join(page.extract_text().split()) for page in PdfReader(destination).pages)
            self.assertIn("Versão beta O registro pode estar incompleto, com intervalos sem áudio ou trechos inaudíveis.", text)
            self.assertNotIn("frames 1 a 1 ausentes", text)
            output = os.environ.get("TOWER_MINUTES_SAMPLE_DIR")
            if output:
                repository.save(record["snapshot_id"], 1, Path(output).resolve() / "ta12-ata-parcial.pdf")

    def test_final_asr_waits_for_room_end_and_transcribes_six_second_blocks(self):
        with ExitStack() as stack:
            room, roles, coord, _, _, store, folder = self.minutes_environment(stack)
            room_id = room["room_id"]
            control = RoomControl(store)
            adapter = RoomBroker(control, room_id, roles["validator"], roles["orchestrator"])
            send = publisher(coord.channel())
            calls = []

            def decode(pcm):
                calls.append((len(pcm), pcm[0]))
                return "Publicação do manual." if pcm[0] == 1 else "Revisão confirmada."

            stt = RoomSTT(store, room_id, roles["stt"], decode, final_only=True)
            repository = Minutes(store, folder / "artefatos")
            minutes = RoomMinutes(room_id, repository, roles["minutes"], self.minutes_model)
            first, session = self.stt_start(control, room)
            for index in range(13):
                self.stt_frame(send, room, first, session, index, b"\1\0" * 8000)
                self.minutes_pump(adapter, stt, minutes, 1)
            self.assertEqual(calls, [])
            self.stt_stop(control, room, 12, 12, "PAUSE")
            self.minutes_pump(adapter, stt, minutes)
            self.assertEqual(calls, [])

            second, session = self.stt_start(control, room, "RESUME")
            self.stt_frame(send, room, second, session, 0, b"\2\0" * 8000)
            self.minutes_pump(adapter, stt, minutes)
            self.assertEqual(calls, [])
            self.stt_stop(control, room, 0, 1)
            self.minutes_pump(adapter, stt, minutes, 5)
            self.assertEqual(calls, [(192_000, 1), (16_000, 1)])
            self.assertEqual(control.snapshot(room_id)["state"], "FINALIZING")

            self.stt_frame(send, room, second, session, 1, b"\2\0" * 1600)
            self.minutes_pump(adapter, stt, minutes, 12)
            self.assertEqual(calls, [(192_000, 1), (16_000, 1), (19_200, 2)])
            self.assertEqual(control.snapshot(room_id)["state"], "CLOSED")
            with store.connection() as conn:
                rows = conn.execute("""SELECT t.token_version,f.start_offset,f.end_offset
                                       FROM transcript_segments f JOIN speaking_turns t USING(turn_id)
                                       WHERE t.room_id=%s ORDER BY t.token_version,f.start_offset""", (room_id,)).fetchall()
                self.assertEqual(rows, [(1, 0, 96_000), (1, 96_000, 104_000), (2, 0, 9600)])
                self.assertIsNone(conn.execute("""SELECT 1 FROM outbox WHERE room_id=%s
                                                 AND routing_key='transcript.partial' LIMIT 1""", (room_id,)).fetchone())
            self.assertEqual(len(repository.available()), 1)

    def acoustic_member(self, stack, room, given, family):
        key = ec.generate_private_key(ec.SECP256R1())
        profile = {"given_name": given, "family_name": family,
                   "csr_pem": client_csr(key), "capture_notice_acknowledged": True,
                   "join_key": room["join_key"]}
        status, response = self.request(f"/v2/rooms/{room['room_id']}/join", profile, request_id=uuid4().hex)
        self.assertEqual(status, 201, response.get("code"))
        files = self.install_issued("acoustic-" + response["device_id"], response, key)
        return response, stack.enter_context(open_connection("127.0.0.1", self.broker_port, room["vhost"], self.ca, files))

    @staticmethod
    def poll_control(room, connection):
        channel = connection.channel()
        try:
            values = []
            while True:
                method, _, body = channel.basic_get(f"q.device.ctrl.{room['device_id']}", auto_ack=True)
                if method is None:
                    return values
                values.append(json.loads(body))
        finally:
            channel.close()

    def test_voice_checks_stable_evidence_and_keeps_prompts_private(self):
        with ExitStack() as stack:
            room, roles, coord = self.stt_room(stack, intents=True)
            first, first_connection = self.acoustic_member(stack, room, "Maria Eduarda", "Costa")
            second, second_connection = self.acoustic_member(stack, room, "Maria Fernanda", "Lima")
            room_id = room["room_id"]
            store = Store(self.dsn)
            now = datetime.now(timezone.utc)
            control = RoomControl(store, lambda: now)
            adapter = RoomBroker(control, room_id, roles["validator"], roles["orchestrator"])
            classifier = RoomIntent(room_id, roles["intent"])
            for member in (first, second):
                self.stt_action(control, member, "device.heartbeat", session_id=member["device_id"], available=True)
            self.stt_start(control, room)

            def speak(text, *, complete=True):
                token = control.snapshot(room_id)["turn"]["turn_id"]

                def persist(tx):
                    db = tx.conn
                    row = db.execute("SELECT COALESCE(max(end_offset),0) FROM transcript_segments WHERE turn_id=%s",
                                     (token,)).fetchone()
                    start = row[0]
                    end = start + 16000
                    tx.save_final_segment(token, uuid4().hex, start, end, text, 1)
                    if complete:
                        db.execute(
                            """INSERT INTO stt_progress (turn_id,cursor_sample,revision,voice_boundary,voice_boundary_at)
                               VALUES (%s,%s,1,%s,clock_timestamp()) ON CONFLICT (turn_id) DO UPDATE SET
                               voice_boundary=EXCLUDED.voice_boundary,voice_boundary_at=EXCLUDED.voice_boundary_at""",
                            (token, end, end),
                        )

                store.apply_once(room_id, "fixture", uuid4().hex, persist)
                adapter.next_tick = 0
                adapter.step()
                classified = classifier.step()
                adapter.step()
                return classified

            def reply(member, prompt, action="CONFIRM_VOICE", **data):
                return control.receive(room_id, member["device_id"], "room.command", {
                    "schema_version": 2, "message_id": uuid4().hex, "room_id": room_id, "action": action,
                    "expected_room_version": prompt["room_version"], "clarification_id": prompt["clarification_id"],
                    "expected_turn_id": prompt["turn_id"], "expected_token_version": prompt["token_version"], **data,
                })

            self.assertFalse(speak("Estou encerrando."))
            self.assertTrue(speak("Tower, encerre a reunião."))
            end = next(item for item in self.poll_control(room, coord) if item["command"] == "VOICE_PROMPT")
            self.assertEqual((end["reason"], control.snapshot(room_id)["state"]), ("END", "ACTIVE"))
            self.assertEqual(reply(room, end, "CANCEL_VOICE"), "ACCEPTED")
            self.assertEqual(reply(room, end), "STALE_STATE")
            self.assertTrue(speak("Tower, passe a palavra para Maria Costa."))
            notes = self.poll_control(room, coord)
            self.assertIn("GIVEN_NAME_REQUIRED", [item.get("reason") for item in notes])
            self.assertFalse(speak("Tower, passe a palavra para Maria Eduarda Costa.", complete=False))
            self.assertEqual(control.snapshot(room_id)["turn"]["phase"], "CURRENT")
            self.assertTrue(speak(""))
            before = time.perf_counter()
            revoking = control.snapshot(room_id)["turn"]
            self.assertEqual(revoking["phase"], "REVOKING")
            self.stt_action(control, room, "device.ack", ack="ACK_REVOKED", turn_id=revoking["turn_id"],
                            token_version=revoking["token_version"], correlation_id=revoking["revoke_message_id"])
            offered = control.snapshot(room_id)["turn"]
            self.assertEqual(offered["device_id"], first["device_id"])
            self.stt_action(control, first, "device.ack", ack="ACK_ACTIVE", turn_id=offered["turn_id"],
                            token_version=offered["token_version"], correlation_id=offered["grant_message_id"])
            self.assertLess(time.perf_counter() - before, 2)
            self.assertTrue(speak("Tower, encerre a reunião."))
            self.assertFalse(any(item["command"] == "VOICE_PROMPT" for item in self.poll_control(first, first_connection)))
            self.assertTrue(speak("Tower, encerrar minha fala."))
            leave = next(item for item in self.poll_control(first, first_connection) if item["command"] == "VOICE_PROMPT")
            self.assertEqual(leave["reason"], "RELEASE_TURN")
            self.assertEqual(reply(first, leave, "CANCEL_VOICE"), "ACCEPTED")
            self.assertTrue(speak("Tower, passe a palavra para Maria."))
            names = next(item for item in self.poll_control(first, first_connection) if item["command"] == "VOICE_PROMPT")
            self.assertEqual(names["reason"], "AMBIGUOUS")
            self.assertEqual({x["device_id"] for x in names["candidates"]}, {first["device_id"], second["device_id"]})
            for member, connection in ((room, coord), (second, second_connection)):
                self.assertFalse(any(item["command"] == "VOICE_PROMPT" for item in self.poll_control(member, connection)))
            self.assertEqual(reply(room, names, target_device_id=second["device_id"]), "STALE_STATE")
            self.assertEqual(reply(first, names, target_device_id=second["device_id"]), "ACCEPTED")
            self.assertEqual(reply(first, names, target_device_id=second["device_id"]), "STALE_STATE")

    def test_sensing_warns_the_coordinator_and_keeps_telemetry_out_of_storage(self):
        with ExitStack() as stack:
            room, roles, coord = self.stt_room(stack)
            first, first_connection = self.acoustic_member(stack, room, "Ana", "Costa")
            second, second_connection = self.acoustic_member(stack, room, "Bruno", "Lima")
            room_id = room["room_id"]
            now = datetime.now(timezone.utc)
            control = RoomControl(Store(self.dsn), lambda: now)
            adapter = RoomBroker(control, room_id, roles["validator"], roles["orchestrator"])
            send = publisher(coord.channel())
            turn, session = self.stt_start(control, room)
            version = control.snapshot(room_id)["room_version"]
            senders = [(member, publisher(conn.channel())) for member, conn in (
                (first, first_connection), (second, second_connection),
            )]
            for member, _ in senders:
                self.stt_action(control, member, "device.heartbeat", session_id=member["device_id"],
                                available=True, passive_capable=True)

            def report():
                adapter.next_tick = 0
                adapter.step()
                return [item for item in self.poll_control(room, coord) if item["command"] == "CAPTURE_QUALITY"]

            for seq in range(4):
                self.stt_frame(send, room, turn, session, seq, bytes(16000))
                adapter.step()
            self.assertIn("UNKNOWN", [item["condition"] for item in report()])
            for idx, (member, publish) in enumerate(senders):
                device = member["device_id"]
                identifier = uuid4().hex
                data = {"schema_version": 2, "room_id": room_id, "device_id": device, "message_id": identifier,
                        "session_id": device, "sensor_mode": "PASSIVE_SENSING", "rms_dbfs": -26.5,
                        "voice_activity_detected": True, "room_version": version, "sample_seq": 1,
                        "timestamp_utc": now.isoformat(), "used_in_minutes": False}
                if idx == 0:
                    publish("tower.ingress." + device, "sensing.ambient", json.dumps({**data, "pcm": "bad"}).encode(),
                            identifier, critical=False)
                    report()
                    self.assertFalse(control.monitors[room_id].nodes)
                publish("tower.ingress." + device, "sensing.ambient", json.dumps(data).encode(), identifier, critical=False)
                conditions = [item["condition"] for item in report()]
                self.assertEqual(conditions[-1], "UNKNOWN" if idx == 0 else "POSSIBLE_CAPTURE_FAILURE")
            for member, conn in ((first, first_connection), (second, second_connection)):
                self.assertFalse(any(item["command"] == "CAPTURE_QUALITY" for item in self.poll_control(member, conn)))
            with control._connect() as db:
                self.assertEqual(db.execute("""SELECT count(*) FROM audio_frames JOIN speaking_turns USING (turn_id)
                                             WHERE room_id=%s""", (room_id,)).fetchone()[0], 4)
                self.assertEqual(db.execute("""SELECT count(*) FROM outbox WHERE routing_key='sensing.ambient'
                                             OR payload->>'command'='CAPTURE_QUALITY'""").fetchone()[0], 0)
            self.assertEqual(set(control.snapshot(room_id)), {"state", "turn", "room_version", "members"})
            now += timedelta(seconds=5)
            self.assertIn("UNKNOWN", [item["condition"] for item in report()])
            now += timedelta(seconds=1)
            self.assertEqual(report(), [])

    @unittest.skipUnless(all(os.environ.get(name) for name in ("TOWER_STT_MODEL_PATH", "TOWER_VOICE_CORPUS",
                                                             "TOWER_VOICE_REPORT")),
                         "TA10 Q5 requer o Whisper e o corpus sintético pt-BR")
    def test_voice_whisper_handoff_and_corpus(self):
        folder = Path(os.environ["TOWER_VOICE_CORPUS"])
        cases = json.loads(Path(__file__).with_name("ta10-corpus.json").read_text(encoding="utf-8"))
        model = LocalWhisper(os.environ["TOWER_STT_MODEL_PATH"], os.environ.get("TOWER_STT_DEVICE", "cuda"))
        model.warmup()
        outcomes = []
        positive_pcm = None
        for case in cases:
            wav = folder / f"{case['id']}.wav"
            pcm, _ = ta09_metrics.load_audio(wav)
            text = "".join(word.text for word in model(pcm)).strip()
            action, name = classify(text)
            outcomes.append({"case": case["id"], "heard": text, "intent": action, "expected": case["intent"],
                             "target": name, "expected_target": case.get("name", ""), "wav_sha256": ta09_metrics.file_hash(wav)})
            if case["id"] == "passar":
                positive_pcm = pcm
        self.assertIsNotNone(positive_pcm)
        with ExitStack() as stack:
            room, roles, coord = self.stt_room(stack, intents=True)
            member, _ = self.acoustic_member(stack, room, "Maria Eduarda", "Costa")
            room_id = room["room_id"]
            store = Store(self.dsn)
            control = RoomControl(store)
            adapter = RoomBroker(control, room_id, roles["validator"], roles["orchestrator"])
            classifier = RoomIntent(room_id, roles["intent"])
            stack.enter_context(store.session())
            stt = RoomSTT(store, room_id, roles["stt"], model)
            self.stt_action(control, member, "device.heartbeat", session_id=member["device_id"], available=True)
            turn, session = self.stt_start(control, room)
            send = publisher(coord.channel())
            speech = positive_pcm + bytes(4 * 32000)
            speech += bytes((-len(speech)) % 16000)
            start = time.monotonic()
            validated = None
            for seq, offset in enumerate(range(0, len(speech), 16000)):
                until = start + (seq + 1) * .5
                while time.monotonic() < until:
                    time.sleep(.01)
                if seq % 4 == 0:
                    self.stt_action(control, room, "device.heartbeat", session_id=session, available=True,
                                    turn_id=turn["turn_id"], token_version=turn["token_version"])
                    self.stt_action(control, member, "device.heartbeat", session_id=member["device_id"], available=True)
                self.stt_frame(send, room, turn, session, seq, speech[offset:offset + 16000])
                adapter.step()
                stt.step()
                adapter.next_tick = 0
                adapter.step()
                classifier.step()
                adapter.step()
                current = control.snapshot(room_id)["turn"]
                if current and current["phase"] == "REVOKING":
                    validated = time.monotonic()
                    break
            with control._connect() as db:
                heard = db.execute(
                    "SELECT text_final FROM transcript_segments WHERE turn_id=%s ORDER BY start_offset",
                    (turn["turn_id"],),
                ).fetchall()
            timings = {"heard_streaming": " ".join(line[0] for line in heard)}
            if validated is not None:
                self.stt_action(control, room, "device.ack", ack="ACK_REVOKED", turn_id=current["turn_id"],
                                token_version=current["token_version"], correlation_id=current["revoke_message_id"])
                offered = control.snapshot(room_id)["turn"]
                self.assertEqual(offered["device_id"], member["device_id"])
                self.stt_action(control, member, "device.ack", ack="ACK_ACTIVE", turn_id=offered["turn_id"],
                                token_version=offered["token_version"], correlation_id=offered["grant_message_id"])
                ready = time.monotonic()
                timings["audio_onset_to_mock_ack_ms"] = round((ready - start) * 1000, 2)
                timings["validated_to_mock_ack_ms"] = round((ready - validated) * 1000, 2)
        false_actions = sum(row["expected"] == "NONE" and row["intent"] != "NONE" for row in outcomes)
        false_targets = sum(row["intent"] == "HANDOFF" and row["target"] != row["expected_target"] for row in outcomes)
        report = {"cases": outcomes, "false_actions": false_actions, "false_targets": false_targets, "handoff": timings}
        Path(os.environ["TOWER_VOICE_REPORT"]).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        self.assertEqual((false_actions, false_targets), (0, 0), outcomes)
        self.assertIsNotNone(validated, timings)

    def stt_action(self, control, room, route, **fields):
        payload = {"message_id": uuid4().hex, "schema_version": 2, "room_id": room["room_id"], **fields}
        result = control.receive(room["room_id"], room["device_id"], route, payload)
        self.assertEqual(result, "ACCEPTED", payload)

    def stt_start(self, control, room, action="START"):
        session = "stt-fixture-" + uuid4().hex
        self.stt_action(control, room, "device.heartbeat", session_id=session, available=True)
        self.stt_action(control, room, "room.command", action=action,
                        expected_room_version=control.snapshot(room["room_id"])["room_version"])
        turn = control.snapshot(room["room_id"])["turn"]
        self.stt_action(control, room, "device.ack", ack="ACK_ACTIVE", turn_id=turn["turn_id"],
                        token_version=turn["token_version"], correlation_id=turn["grant_message_id"])
        return turn, session

    def stt_stop(self, control, room, attempted, produced, action="END"):
        self.stt_action(control, room, "room.command", action=action,
                        expected_room_version=control.snapshot(room["room_id"])["room_version"])
        turn = control.snapshot(room["room_id"])["turn"]
        self.stt_action(control, room, "device.ack", ack="ACK_REVOKED", turn_id=turn["turn_id"],
                        token_version=turn["token_version"], correlation_id=turn["revoke_message_id"],
                        last_attempted_chunk_seq=attempted, last_produced_chunk_seq=produced)

    @staticmethod
    def stt_frame(send, room, turn, session, index, pcm):
        message_id = uuid4().hex
        headers = {"schema_version": 2, "message_id": message_id, "room_id": room["room_id"],
                   "device_id": room["device_id"], "turn_id": turn["turn_id"], "token_version": turn["token_version"],
                   "session_id": session, "chunk_seq": index, "sample_offset": index * 8000,
                   "sample_rate": 16000, "channels": 1, "format": "pcm_s16le", "final": len(pcm) < 16000,
                   "duration_ms": (len(pcm) + 31) // 32, "timestamp_utc": datetime.now(timezone.utc).isoformat()}
        send(f"tower.ingress.{room['device_id']}", "audio.frame", pcm, message_id,
             headers=headers, content_type="application/octet-stream")

    def test_stt_revisions_restart_and_history_use_real_tower_queues(self):
        with ExitStack() as stack:
            room, roles, coord = self.stt_room(stack)
            room_id = room["room_id"]
            store = Store(self.dsn)
            control = RoomControl(store)
            adapter = RoomBroker(control, room_id, roles["validator"], roles["orchestrator"])
            send = publisher(coord.channel())
            reader = coord.channel()
            turn, session = self.stt_start(control, room)
            pending = iter(("rascunho", "revisão"))
            worker = RoomSTT(store, room_id, roles["stt"], lambda pcm: (Word(3200, 25000, next(pending)),))

            def receive(queue):
                values = []
                while True:
                    method, _, body = reader.basic_get(queue, auto_ack=True)
                    if method is None:
                        return values
                    values.append(json.loads(body))

            for seq in (2, 0, 1, 3, 4, 5):
                self.stt_frame(send, room, turn, session, seq, b"\1\0" * 8000)
                adapter.step()
                worker.step()
                adapter.step()
            items = receive(f"q.device.live.{room['device_id']}")
            self.assertEqual([(item["segment_id"], item["revision"], item["text"]) for item in items],
                             [("seg-0", 1, "rascunho"), ("seg-0", 2, "revisão")])
            self.stt_stop(control, room, 5, 6)
            self.stt_frame(send, room, turn, session, 6, b"\1\0" * 1500)
            adapter.step()
            restarted = RoomSTT(Store(self.dsn), room_id, roles["stt"],
                                lambda pcm: (Word(3200, 49000, "texto final"),))
            for _ in range(3):
                restarted.step()
                adapter.step()
            items = receive(f"q.device.live.{room['device_id']}")
            self.assertEqual([item.get("text") for item in items], ["texto final", None])
            self.assertEqual(items[0]["revision"], 3)
            self.assertTrue(items[1]["finals_persisted"])
            self.assertEqual(items[1]["last_durably_admitted_contiguous_seq"], 6)

            self.stt_action(RoomControl(Store(self.dsn)), room, "room.command", action="GET_TRANSCRIPT")
            adapter.step()
            history = [item for item in receive(f"q.device.ctrl.{room['device_id']}")
                       if item.get("command") == "TRANSCRIPT_HISTORY"]
            self.assertEqual([item["text"] for item in history[0]["segments"]], ["texto final"])
            self.assertEqual(history[0]["segments"][0]["speaker"], "Maria Eduarda Costa")

    def test_stt_drain_separates_audio_on_each_side_of_an_explicit_gap(self):
        self.exercise_stt_gap(final_only=False)

    def test_final_asr_keeps_audio_on_each_side_of_an_explicit_gap(self):
        self.exercise_stt_gap(final_only=True)

    def exercise_stt_gap(self, *, final_only):
        with ExitStack() as stack:
            room, roles, coord = self.stt_room(stack)
            room_id = room["room_id"]
            now = datetime.now(timezone.utc)
            store = Store(self.dsn)
            control = RoomControl(store, lambda: now)
            adapter = RoomBroker(control, room_id, roles["validator"], roles["orchestrator"])
            send = publisher(coord.channel())
            reader = coord.channel()
            turn, session = self.stt_start(control, room)
            inputs = []

            def decode(pcm):
                inputs.append(pcm)
                text = "antes" if len(inputs) == 1 else "depois"
                return text if final_only else (Word(0, 4000, text),)

            worker = RoomSTT(store, room_id, roles["stt"], decode, final_only=final_only)
            for seq, body in [(0, b"\1\0" * 8000), (2, b"\2\0" * 8000)]:
                self.stt_frame(send, room, turn, session, seq, body)
                adapter.step()
            self.stt_stop(control, room, 2, 2)
            worker.step()
            self.assertEqual(inputs, [], "Uma lacuna recuperável mantém o corte aberto")
            now += timedelta(seconds=31)
            control.tick(room_id)
            for _ in range(5):
                worker.step()
                adapter.step()
            live = []
            while True:
                method, _, data = reader.basic_get(f"q.device.live.{room['device_id']}", auto_ack=True)
                if method is None:
                    break
                live.append(json.loads(data))
            self.assertEqual(inputs, [b"\1\0" * 8000, b"\2\0" * 8000])
            self.assertEqual([(item["start_ms"], item["text"]) for item in live if item.get("status") == "FINAL"],
                             [(0, "antes"), (1000, "depois")])
            self.assertEqual(live[-1]["gaps"], [{"first_seq": 1, "last_seq": 1}])
            self.assertEqual(live[-1]["last_durably_admitted_contiguous_seq"], 0)

    @unittest.skipUnless(all(os.environ.get(name) for name in (
        "TOWER_ANDROID_TEST_SERIAL", "TOWER_STT_MODEL_PATH", "TOWER_STT_WAV", "TOWER_STT_REPORT",
    )), "TA09 Q5 requer checkpoint, WAV pt-BR, relatório e um Android")
    def test_stt_portuguese_corpus_measures_actual_apk_drawing(self):
        checkpoint = Path(os.environ["TOWER_STT_MODEL_PATH"])
        wav = Path(os.environ["TOWER_STT_WAV"])
        pcm, onset = ta09_metrics.load_audio(wav)
        device = os.environ.get("TOWER_STT_DEVICE", "cuda")
        began = time.perf_counter()
        decode = LocalWhisper(checkpoint, device)
        loaded = time.perf_counter()
        decode.warmup()
        warmed = time.perf_counter()
        baseline_words = ta09_metrics.normalized("".join(word.text for word in decode(pcm)))
        ref = ta09_metrics.normalized(ta09_metrics.REFERENCE)
        runtime = {"model_revision": checkpoint.name, "model_sha256": ta09_metrics.file_hash(checkpoint / "model.bin"),
                   "device": device, "precision": "float16" if device == "cuda" else "int8",
                   "whisper": importlib.metadata.version("faster-whisper"),
                   "ctranslate2": importlib.metadata.version("ctranslate2"),
                   "load_ms": round((loaded - began) * 1000, 1), "warmup_ms": round((warmed - loaded) * 1000, 1),
                   "full_clip_wer": ta09_metrics.error_rate(ref, baseline_words),
                   "full_clip_cer": ta09_metrics.error_rate("".join(ref), "".join(baseline_words))}
        repetitions = 3
        serial = os.environ["TOWER_ANDROID_TEST_SERIAL"]

        def adb(device, *args):
            result = subprocess.run([os.environ.get("TOWER_ADB", "adb"), "-s", device, *args],
                                    check=True, capture_output=True, text=True, timeout=135)
            return result.stdout

        for port in (self.https_port, self.broker_port):
            tcp = f"tcp:{port}"
            adb(serial, "reverse", tcp, tcp)
            self.addCleanup(adb, serial, "reverse", "--remove", tcp)
        clock = ta09_metrics.adb_clock(adb, serial)
        starts = {}
        send_lateness = []
        with ThreadPoolExecutor(max_workers=2) as pool, ExitStack() as stack:
            room, roles, coord = self.stt_room(stack, defer_stt=True)
            room_id = room["room_id"]
            store = Store(self.dsn)
            control = RoomControl(store)
            adapter = RoomBroker(control, room_id, roles["validator"], roles["orchestrator"])
            stack.enter_context(store.session())
            stop_inference = Event()
            stack.callback(stop_inference.set)

            def infer():
                with (open_connection("127.0.0.1", self.broker_port, room["vhost"], self.ca, roles["stt"]) as connection,
                      store.session()):
                    worker = RoomSTT(store, room_id, connection, decode)
                    while not stop_inference.is_set():
                        if not worker.step():
                            stop_inference.wait(.025)

            inference = pool.submit(infer)
            send = publisher(coord.channel())
            ca = base64.b64encode(self.ca.read_bytes()).decode("ascii")
            joined = Queue()
            join = self.service.join

            def observe_join(*args, **kwargs):
                response = join(*args, **kwargs)
                joined.put(response)
                return response

            stack.enter_context(patch.object(self.service, "join", side_effect=observe_join))
            result = pool.submit(adb, serial, "shell", "am", "instrument", "-w",
                                 "-e", "class", "br.ufg.towerai.TranscriptionRenderTest",
                                 "-e", "towerOrigin", f"https://127.0.0.1:{self.https_port}",
                                 "-e", "towerCa", ca, "-e", "towerRoomId", room_id,
                                 "-e", "towerJoinKey", room["join_key"], "-e", "towerTurns", str(repetitions),
                                 "br.ufg.towerai.finalapp.test/androidx.test.runner.AndroidJUnitRunner")

            def pump():
                if inference.done():
                    inference.result()
                adapter.step()

            def wait_for(predicate):
                deadline = time.monotonic() + 20
                while time.monotonic() < deadline:
                    pump()
                    if predicate():
                        return
                    if result.done():
                        self.fail(result.result())
                    time.sleep(.02)
                self.fail("O Android ou o worker não atingiu o estado esperado")

            def present():
                with control._connect() as db:
                    return db.execute("SELECT 1 FROM room_presence WHERE room_id=%s AND device_id<>%s",
                                      (room_id, room["device_id"])).fetchone()

            # As in the two-APK test, wait for ingress to provision the participant queues before polling them.
            joined.get(timeout=25)
            wait_for(present)
            with self.assertLogs("tower_stt.worker", level="INFO") as metrics:
                for attempt in range(repetitions):
                    turn, session = self.stt_start(control, room, "START" if attempt == 0 else "RESUME")
                    starts[turn["token_version"]] = time.time_ns() / 1e6
                    anchor = time.monotonic()
                    frames = [pcm[offset:offset + 16000] for offset in range(0, len(pcm), 16000)]
                    regular = len(pcm) // 16000
                    for index, frame in enumerate(frames[:regular]):
                        target = anchor + (index + 1) * .5
                        while time.monotonic() < target:
                            pump()
                            time.sleep(.01)
                        if index % 4 == 0:
                            self.stt_action(control, room, "device.heartbeat", session_id=session, available=True,
                                            turn_id=turn["turn_id"], token_version=turn["token_version"],
                                            last_produced_chunk_seq=index - 1)
                        send_lateness.append((time.monotonic() - target) * 1000)
                        self.stt_frame(send, room, turn, session, index, frame)
                        pump()
                    if regular < len(frames):
                        while time.monotonic() < anchor + len(pcm) / 32000:
                            pump()
                            time.sleep(.01)
                    self.stt_stop(control, room, regular - 1, len(frames) - 1, "PAUSE")
                    if regular < len(frames):
                        self.stt_frame(send, room, turn, session, regular, frames[-1])

                    def drained():
                        with control._connect() as db:
                            return db.execute("SELECT 1 FROM stt_progress WHERE turn_id=%s AND drained_at IS NOT NULL",
                                              (turn["turn_id"],)).fetchone()

                    wait_for(drained)
            self.stt_action(control, room, "room.command", action="END",
                            expected_room_version=control.snapshot(room_id)["room_version"])
            deadline = time.monotonic() + 20
            while not result.done() and time.monotonic() < deadline:
                pump()
                time.sleep(.03)
            output = result.result(timeout=2)
            self.assertIn("OK (1 test)", output)
            with control._connect() as db:
                finals = db.execute(
                    """SELECT token_version, string_agg(text_final, ' ' ORDER BY start_offset)
                       FROM transcript_segments JOIN speaking_turns USING (turn_id)
                       WHERE room_id=%s GROUP BY token_version ORDER BY token_version""", (room_id,),
                ).fetchall()
        waveform = {"name": wav.name, "sha256": ta09_metrics.file_hash(wav), "onset_trim_ms": onset,
                    "pcm_duration_ms": len(pcm) / 32, "reference": ta09_metrics.REFERENCE, "repetitions": repetitions}
        report = ta09_metrics.summarize(output, starts, clock, finals, runtime, waveform, metrics.output)
        report["fixture_send_lateness_ms"] = ta09_metrics.distribution(send_lateness)
        Path(os.environ["TOWER_STT_REPORT"]).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        self.assertEqual(len(report["first_by_turn_ms"]), repetitions)
        self.assertEqual(len(report["final_errors"]), repetitions)
        self.assertGreater(report["continuous_display_ms"]["n"], 0)

    def test_pair_create_join_publish_and_revoke_use_real_tls(self):
        coordinator = ec.generate_private_key(ec.SECP256R1())
        profile = {"given_name": "Maria Eduarda", "family_name": "Oliveira Costa",
                   "csr_pem": client_csr(coordinator), "capture_notice_acknowledged": True}
        self.assertEqual(self.request("/v2/rooms", profile, request_id="room")[0], 401)
        code = self.service.new_pairing_code()
        status, paired = self.request("/v2/coordinator/pairing/redeem", {**profile, "pairing_code": code})
        self.assertEqual(status, 201, paired.get("code"))
        paired_files = self.install_issued("pair", paired, coordinator)
        status, room = self.request("/v2/rooms", profile, paired_files, "room")
        self.assertEqual(status, 201, room.get("code"))
        self.assertEqual(room["role"], "COORDINATOR")
        self.assertTrue(code != room["join_key"], "A chave da sala deve ser independente do pareamento")
        self.assertRegex(room["history_key"], f"^{room['room_id']}[.][0-9a-f]{{32}}$")
        self.assertNotEqual(room["history_key"].split(".")[1], room["join_key"])
        self.assertTrue(self.request("/v2/rooms", profile, paired_files, "room") == (201, room),
                        "A repetição deve devolver a mesma sala")

        # A device certificate from the same CA does not authorize the administration API.
        admin_port = int(self.admin_url.rsplit(":", 1)[1])
        self.assertEqual(self.request("/v1/rooms/sync", {}, paired_files, port=admin_port)[0], 403)
        coordinator_session = self.install_issued("coord-broker", room, coordinator)
        with closing(open_connection("127.0.0.1", self.broker_port, room["vhost"], self.ca, coordinator_session)) as conn:
            publisher(conn.channel())("tower.ingress." + room["device_id"], "room.command",
                                      b"coordinator-fixture", "coord-fixture")

        participant = ec.generate_private_key(ec.SECP256R1())
        join_body = {**profile, "given_name": "Ana", "family_name": "Costa",
                     "csr_pem": client_csr(participant), "join_key": room["join_key"]}
        path = f"/v2/rooms/{room['room_id']}/join"
        self.assertEqual(self.request(path, {**join_body, "capture_notice_acknowledged": False},
                                      request_id="join")[0], 400)
        status, joined = self.request(path, join_body, request_id="join")
        self.assertEqual(status, 201, joined.get("code"))
        self.assertEqual(joined["role"], "PARTICIPANT")
        self.assertNotIn("history_key", joined)
        participant_session = self.install_issued("participant", joined, participant)
        rogue = test_authority().issue("tower-device-" + joined["device_id"], participant.public_key(),
                                       datetime.now(timezone.utc))
        invalid_session = self.write_credential("untrusted-participant", rogue, participant)
        with self.assertRaises(pika.exceptions.AMQPConnectionError):
            open_connection("127.0.0.1", self.broker_port, room["vhost"], self.ca, invalid_session)
        conn = open_connection("127.0.0.1", self.broker_port, room["vhost"], self.ca, participant_session)
        try:
            publisher(conn.channel())("tower.ingress." + joined["device_id"], "room.command",
                                      b"participant-fixture", "part-fixture")
            self.service.revoke(room["room_id"], joined["device_id"])
            with self.assertRaises(pika.exceptions.AMQPConnectionError):
                conn.process_data_events(time_limit=5)
        finally:
            if conn.is_open:
                conn.close()
        with self.assertRaises(pika.exceptions.AMQPConnectionError):
            open_connection("127.0.0.1", self.broker_port, room["vhost"], self.ca, participant_session)

    def test_sensor_room_pairs_and_joins_without_a_profile(self):
        host = ec.generate_private_key(ec.SECP256R1())
        notice = {"csr_pem": client_csr(host), "capture_notice_acknowledged": True}
        status, paired = self.request("/v3/host/pair", {**notice, "pairing_code": self.service.new_pairing_code()})
        self.assertEqual(status, 201, paired)
        credential = self.install_issued("sensor-pair", paired, host)
        self.assertEqual(self.request("/v3/rooms", {**notice, "duration_seconds": 0}, credential, "sensor-room")[0], 400)
        request = {**notice, "duration_seconds": 120}
        sync = self.service.sync_broker
        visible_during_sync = []

        def observe_sync(payload):
            room_id = payload["room_id"]
            with Store(self.dsn).connection() as conn:
                visible_during_sync.append(room_id in control_rooms(conn))
                sync(payload)
                visible_during_sync.append(room_id in control_rooms(conn))

        with patch.object(self.service, "sync_broker", side_effect=observe_sync):
            status, room = self.request("/v3/rooms", request, credential, "sensor-room")
        self.assertEqual(status, 201, room)
        self.assertEqual(visible_during_sync, [False, False])
        with Store(self.dsn).connection() as conn:
            self.assertIn(room["room_id"], control_rooms(conn))
        self.assertRegex(room["join_key"], r"^[0-9]{6}$")
        self.assertEqual(self.request("/v3/rooms", request, credential, "sensor-room"), (201, room))

        for index in range(3):
            member = ec.generate_private_key(ec.SECP256R1())
            request = {**notice, "csr_pem": client_csr(member), "join_code": room["join_key"]}
            status, joined = self.request("/v3/rooms/join", request, request_id=f"sensor-member-{index}")
            self.assertEqual(status, 201, joined)
            self.assertEqual(joined["room_id"], room["room_id"])
            self.assertEqual(joined["role"], "PARTICIPANT")
            self.assertNotIn("history_key", joined)
            device = self.install_issued(f"sensor-member-{index}", joined, member)
            with closing(open_connection("127.0.0.1", self.broker_port, room["vhost"], self.ca, device)) as connection:
                self.assertTrue(connection.is_open)
        with self.service._connect() as conn:
            names = conn.execute("SELECT full_name FROM participants WHERE room_id=%s", (room["room_id"],)).fetchall()
        self.assertEqual(names, [{"full_name": None}] * 4)

    def test_sensor_timer_counts_only_active_time_and_revokes_the_join_code(self):
        key = ec.generate_private_key(ec.SECP256R1())
        notice = {"csr_pem": client_csr(key), "capture_notice_acknowledged": True}
        status, paired = self.request("/v3/host/pair", {**notice, "pairing_code": self.service.new_pairing_code()})
        self.assertEqual(status, 201, paired)
        credential = self.install_issued("sensor-clock", paired, key)
        status, room = self.request("/v3/rooms", {**notice, "duration_seconds": 2}, credential, "sensor-clock")
        self.assertEqual(status, 201, room)
        now = datetime.now(timezone.utc)
        control = RoomControl(Store(self.dsn), clock=lambda: now)
        rid, host = room["room_id"], room["device_id"]

        def send(route, **fields):
            return control.receive(rid, host, route, {"schema_version": 2, "room_id": rid,
                                                       "message_id": uuid4().hex, **fields})

        def command(action):
            return send("room.command", action=action, expected_room_version=control.snapshot(rid)["room_version"])

        def present():
            self.assertEqual(send("device.heartbeat", session_id="host", available=True), "ACCEPTED")

        def revoked():
            turn = control.snapshot(rid)["turn"]
            self.assertEqual(send("device.ack", ack="ACK_REVOKED", turn_id=turn["turn_id"],
                                  token_version=turn["token_version"], correlation_id=turn["revoke_message_id"]), "ACCEPTED")

        present()
        self.assertEqual(command("START"), "ACCEPTED")
        self.assertEqual(command("CONFIRM_VOICE"), "REJECTED")
        now += timedelta(seconds=1)
        self.assertEqual(command("PAUSE"), "ACCEPTED")
        revoked()
        now += timedelta(seconds=20)
        control.tick(rid)
        self.assertEqual(control.snapshot(rid)["state"], "PAUSED")
        present()
        self.assertEqual(command("RESUME"), "ACCEPTED")
        now += timedelta(seconds=1)
        control.tick(rid)
        self.assertEqual(control.snapshot(rid)["state"], "FINALIZING")
        revoked()
        control.tick(rid)
        with self.service._connect() as conn:
            result = conn.execute("SELECT ended_by,stage FROM room_finalizations WHERE room_id=%s", (rid,)).fetchone()
            self.assertEqual(result, {"ended_by": "TIMER", "stage": "BUILDING"})
            self.assertIsNone(conn.execute("SELECT join_code FROM sensor_rooms WHERE room_id=%s", (rid,)).fetchone()["join_code"])

    def test_member_queue_is_visible_only_after_broker_provisioning(self):
        with ExitStack() as stack:
            room, _, _ = self.stt_room(stack)
            control = RoomControl(Store(self.dsn))
            seen_while_pending = []
            provision = self.service.sync_broker

            def before_provisioning(change):
                seen_while_pending.extend(item["device_id"] for item in control.snapshot(room["room_id"])["members"])
                provision(change)

            with patch.object(self.service, "sync_broker", side_effect=before_provisioning):
                member, _ = self.acoustic_member(stack, room, "Sensor", "Bancada")
            self.assertEqual(seen_while_pending, [room["device_id"]])
            self.assertEqual({item["device_id"] for item in control.snapshot(room["room_id"])["members"]},
                             {room["device_id"], member["device_id"]})

    def test_multichannel_capture_deduplicates_per_device_and_builds_minutes_after_drain(self):
        self.exercise_multichannel_capture()

    @unittest.skipUnless(os.environ.get("TOWER_MULTICHANNEL_TEST_CORPUS")
                         and (os.environ.get("TOWER_MINUTES_TEST_URL") or os.environ.get("TOWER_MINUTES_GGUF")),
                         "TA14 multicanal requer o corpus local e os modelos reais")
    def test_multichannel_real_models_publish_the_minutes_pdf(self):
        self.exercise_multichannel_capture(Path(os.environ["TOWER_MULTICHANNEL_TEST_CORPUS"]))

    def exercise_multichannel_capture(self, corpus=None):
        import wave
        from pika.data import LongLong
        from pypdf import PdfReader
        from tower_minutes.model import LocalMinutes
        from tower_minutes.runtime import ManagedMinutes
        from tower_multichannel.pipeline import process

        samples_by_channel = []
        if corpus:
            manifest = json.loads(corpus.read_text(encoding="utf-8"))
            for channel in manifest["channels"]:
                with wave.open(str(corpus.parent / channel["wav"]), "rb") as wav:
                    self.assertEqual((wav.getframerate(), wav.getnchannels(), wav.getsampwidth()), (16_000, 1, 2))
                    samples_by_channel.append(wav.readframes(wav.getnframes()))
        else:
            samples_by_channel = [bytes([index + 1, 0]) * 96_000 for index in range(2)]

        with ExitStack() as stack:
            host_key = ec.generate_private_key(ec.SECP256R1())
            notice = {"csr_pem": client_csr(host_key), "capture_notice_acknowledged": True}
            status, paired = self.request("/v3/host/pair", {**notice, "pairing_code": self.service.new_pairing_code()})
            self.assertEqual(status, 201, paired)
            files = self.install_issued("multi-pair", paired, host_key)
            with patch.object(self.service, "multichannel", True):
                status, room = self.request("/v3/rooms", notice, files, uuid4().hex)
            self.assertEqual(status, 201, room)
            clients = [(room, host_key)]
            for _ in samples_by_channel[1:]:
                key = ec.generate_private_key(ec.SECP256R1())
                status, member = self.request("/v3/rooms/join",
                    {**notice, "csr_pem": client_csr(key), "join_code": room["join_key"]}, request_id=uuid4().hex)
                self.assertEqual(status, 201, member)
                clients.append((member, key))
            rid = room["room_id"]

            def connect(credentials, owner=stack):
                return owner.enter_context(open_connection("127.0.0.1", self.broker_port, rid, self.ca, credentials))

            roles = {}
            for role in ("validator", "orchestrator", "minutes"):
                key = ec.generate_private_key(ec.SECP256R1())
                certificate = self.authority.issue(f"tower-svc-{role}", key.public_key(), datetime.now(timezone.utc))
                roles[role] = connect(self.write_credential(f"multi-{role}", certificate, key))
            origin = now = datetime.now(timezone.utc)
            store = Store(self.dsn)
            control = RoomControl(store, lambda: now)
            adapter = RoomBroker(control, rid, roles["validator"], roles["orchestrator"])
            for client, _ in clients:
                device = client["device_id"]
                self.assertEqual(control.receive(rid, device, "device.heartbeat", {
                    "schema_version": 2, "message_id": uuid4().hex, "room_id": rid, "session_id": device,
                    "available": True,
                }), "ACCEPTED")
            self.stt_action(control, room, "room.command", action="START",
                            expected_room_version=control.snapshot(rid)["room_version"])
            view = control.snapshot(rid)
            self.assertEqual(view["state"], "ACTIVE")
            self.assertTrue(view["multichannel"])
            self.assertIsNone(view["turn"])
            now += timedelta(seconds=max(map(len, samples_by_channel)) / 32_000)
            blobs = {}
            device_links = stack.enter_context(ExitStack())
            for index, ((client, key), signal) in enumerate(zip(clients, samples_by_channel)):
                device = client["device_id"]
                credential = self.install_issued(f"multi-device-{index}", client, key)
                writer = publisher(connect(credential, device_links).channel())
                stream_id = uuid4().hex
                for sequence, start in enumerate(range(0, len(signal), 192_000)):
                    pcm = signal[start:start + 192_000]
                    end = start + len(pcm)
                    blobs[device, sequence] = pcm
                    mid = uuid4().hex
                    headers = {"schema_version": 4, "message_id": mid, "room_id": rid, "device_id": device,
                               "room_version": LongLong(view["room_version"]), "stream_id": stream_id,
                               "chunk_seq": LongLong(sequence),
                               "timestamp_utc": (origin + timedelta(seconds=start / 32_000)).isoformat(),
                               "capture_end_utc": (origin + timedelta(seconds=end / 32_000)).isoformat(),
                               "final": end == len(signal)}
                    for _ in range(2 if sequence == 0 else 1):
                        writer(f"tower.ingress.{device}", "audio.frame", pcm, mid,
                               content_type="application/octet-stream", headers=headers)
            for _ in range(max(map(len, samples_by_channel)) // 192_000 + 3):
                adapter.step()
            device_links.close()
            self.stt_action(control, room, "room.command", action="END",
                            expected_room_version=view["room_version"])
            folder = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="tower-multichannel-")))
            repository = Minutes(store, folder)
            model = self.minutes_model
            if corpus:
                if checkpoint := os.environ.get("TOWER_MINUTES_GGUF"):
                    model = ManagedMinutes(checkpoint, os.environ["TOWER_MINUTES_CPU_SERVER"],
                                           os.environ.get("TOWER_MINUTES_GPU_SERVER"))
                else:
                    model = LocalMinutes(os.environ["TOWER_MINUTES_TEST_URL"])
            executor = stack.enter_context(ThreadPoolExecutor(max_workers=1)) if corpus else None
            worker = RoomMinutes(rid, repository, roles["minutes"], model, executor=executor)
            self.assertFalse(worker.step())

            def acoustic(started, periods, chunks, read_pcm):
                self.assertEqual(started, origin)
                self.assertEqual(list(periods.values()), [(origin, now - timedelta(seconds=12))])
                self.assertEqual({(row["device_id"], row["seq"]): read_pcm(row) for row in chunks}, blobs)
                self.assertEqual(len(chunks), len(blobs))
                if corpus:
                    return process(started, periods, chunks, read_pcm)
                return {"warnings": [], "net_audio_ms": 6000, "segments": [{
                    "speaker_id": "SPEAKER_00", "start_ms": 1000, "end_ms": 2300,
                    "text": "Decidimos revisar a arquitetura.", "overlapping": True,
                    "confidence": .9, "low_confidence": False,
                }]}

            now += timedelta(seconds=12)
            with patch("tower_multichannel.pipeline.process", side_effect=acoustic) as run:
                deadline = time.monotonic() + (360 if corpus else 5)
                while control.snapshot(rid)["state"] == "FINALIZING" and time.monotonic() < deadline:
                    adapter.next_tick = 0
                    adapter.step()
                    worker.step()
                    if corpus:
                        time.sleep(.1)
                self.assertEqual(run.call_count, 1)
            self.assertEqual(control.snapshot(rid)["state"], "CLOSED")
            pdf = repository.available()[0]
            path = folder / pdf["local_path"]
            text = " ".join(page.extract_text() for page in PdfReader(path).pages)
            self.assertIn("SPEAKER_00", text)
            if not corpus:
                self.assertIn("fala sobreposta", text)
            with store.connection() as conn:
                result, = conn.execute("SELECT result FROM multichannel_transcripts WHERE snapshot_id=%s",
                                       (pdf["snapshot_id"],)).fetchone()
            if corpus:
                self.assertEqual(result["channels"], len(samples_by_channel))
                if destination := os.environ.get("TOWER_MULTICHANNEL_TEST_EVIDENCE"):
                    target = Path(destination)
                    target.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(path, target / "ata-alpha6.pdf")
                    (target / "transcricao-alpha6.json").write_text(
                        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8",
                    )

    def test_sensor_source_switches_after_three_quality_windows_through_rabbitmq(self):
        self.exercise_sensor_source(with_active_readings=True)

    def test_sensor_source_switches_and_admits_member_audio_without_holder_readings(self):
        self.exercise_sensor_source(with_active_readings=False)

    def exercise_sensor_source(self, *, with_active_readings):
        with ExitStack() as stack:
            host_key = ec.generate_private_key(ec.SECP256R1())
            notice = {"csr_pem": client_csr(host_key), "capture_notice_acknowledged": True}
            status, paired = self.request("/v3/host/pair", {**notice, "pairing_code": self.service.new_pairing_code()})
            self.assertEqual(status, 201, paired)
            status, room = self.request("/v3/rooms", notice, self.install_issued("switch-pair", paired, host_key), uuid4().hex)
            self.assertEqual(status, 201, room)
            key = ec.generate_private_key(ec.SECP256R1())
            member_body = {**notice, "csr_pem": client_csr(key), "join_code": room["join_key"]}
            status, member = self.request("/v3/rooms/join", member_body, request_id=uuid4().hex)
            self.assertEqual(status, 201, member)
            rid = room["room_id"]

            def connect(credential):
                return stack.enter_context(open_connection("127.0.0.1", self.broker_port, rid, self.ca, credential))

            roles = []
            for role in ("validator", "orchestrator"):
                private = ec.generate_private_key(ec.SECP256R1())
                cert = self.authority.issue(f"tower-svc-{role}", private.public_key(), datetime.now(timezone.utc))
                roles.append(connect(self.write_credential(f"switch-{role}", cert, private)))
            devices = tuple(item["device_id"] for item in (room, member))
            ports = [publisher(connect(self.install_issued(f"switch-{index}", item, credential)).channel())
                     for index, (item, credential) in enumerate(((room, host_key), (member, key)))]
            now = datetime.now(timezone.utc)
            control = RoomControl(Store(self.dsn), clock=lambda: now)
            adapter = RoomBroker(control, rid, *roles)

            def send(device, route, **fields):
                return control.receive(rid, device, route, {"schema_version": 2, "room_id": rid,
                                                            "message_id": uuid4().hex, **fields})

            for device in devices:
                self.assertEqual(send(device, "device.heartbeat", session_id=device, available=True), "ACCEPTED")
            before = control.snapshot(rid)
            self.assertEqual(send(devices[0], "room.command", action="START", expected_room_version=before["room_version"]),
                             "ACCEPTED")
            turn = control.snapshot(rid)["turn"]
            self.assertEqual(send(devices[0], "device.ack", ack="ACK_ACTIVE", turn_id=turn["turn_id"],
                                  token_version=turn["token_version"], correlation_id=turn["grant_message_id"]), "ACCEPTED")
            version = control.snapshot(rid)["room_version"]
            for window in range(3, 6):
                now += timedelta(seconds=3 if window == 3 else 1)
                for index, device in enumerate(devices):
                    heartbeat = {"turn_id": turn["turn_id"], "token_version": turn["token_version"]} if index == 0 else {}
                    send(device, "device.heartbeat", session_id=device, available=True, **heartbeat)
                    if index == 0 and not with_active_readings:
                        continue
                    identifier = uuid4().hex
                    candidate = {"schema_version": 3, "room_id": rid, "device_id": device, "session_id": device,
                                 "message_id": identifier, "timestamp_utc": now.isoformat(), "room_version": version,
                                 "sample_seq": window, "sensor_mode": "PASSIVE_SENSING" if index else "ACTIVE_CAPTURE",
                                 "used_in_minutes": False, "voice_activity_detected": True, "rms_dbfs": -18,
                                 "snr_db": 25 if index else 10, "clipped_fraction": 0.0}
                    ports[index](f"tower.ingress.{device}", "sensing.ambient", json.dumps(candidate).encode(), identifier)
                adapter.next_tick = 0
                adapter.step()
                observed = control.snapshot(rid)["turn"]
                self.assertEqual(observed["phase"], "CURRENT" if window < 5 else "REVOKING")
            self.assertEqual(send(devices[0], "device.ack", ack="ACK_REVOKED", turn_id=turn["turn_id"],
                                  token_version=turn["token_version"], correlation_id=observed["revoke_message_id"]),
                             "ACCEPTED")
            offered = control.snapshot(rid)["turn"]
            self.assertEqual(offered["device_id"], devices[1])
            self.assertEqual(send(devices[1], "device.ack", ack="ACK_ACTIVE", turn_id=offered["turn_id"],
                                  token_version=offered["token_version"], correlation_id=offered["grant_message_id"]),
                             "ACCEPTED")
            self.stt_frame(ports[1], member, offered, devices[1], 0, b"\1\0" * 8000)
            adapter.step()
            with control.store.connection() as conn:
                self.assertEqual(conn.execute("SELECT byte_size FROM audio_frames WHERE turn_id=%s",
                                              (offered["turn_id"],)).fetchone(), (16000,))

    @unittest.skipUnless(os.environ.get("TOWER_ANDROID_TEST_SERIAL"), "Bancada Android é opcional nesta suíte")
    def test_android_keystore_certificate_connects_to_rabbitmq(self):
        self.exercise_android_pair()

    @unittest.skipUnless(os.environ.get("TOWER_ANDROID_TEST_SERIAL") and os.environ.get("TOWER_ANDROID_TEST_PEER"),
                         "TA07 requer dois Androids de teste")
    def test_two_androids_transfer_resume_transport_and_deliver_real_pcm_to_stt_queue(self):
        self.exercise_android_pair(meeting=True)

    def exercise_android_pair(self, meeting=False):
        serial = os.environ["TOWER_ANDROID_TEST_SERIAL"]
        peer = os.environ.get("TOWER_ANDROID_TEST_PEER")
        if peer:
            self.assertNotEqual(peer, serial)

        def adb(device, *args):
            completed = subprocess.run(
                [os.environ.get("TOWER_ADB", "adb"), "-s", device, *args],
                text=True, capture_output=True, timeout=90,
            )
            if completed.returncode:
                raise RuntimeError(completed.stdout + completed.stderr)
            return completed.stdout

        for device in filter(None, (serial, peer)):
            for port in (self.https_port, self.broker_port):
                tcp = f"tcp:{port}"
                adb(device, "reverse", tcp, tcp)
                self.addCleanup(adb, device, "reverse", "--remove", tcp)
        ca = base64.b64encode(self.ca.read_bytes()).decode("ascii")

        def instrument(device, **arguments):
            extra = [item for key, value in arguments.items() for item in ("-e", key, value)]
            result = adb(device, "shell", "am", "instrument", "-w",
                         "-e", "class", "br.ufg.towerai.IngressConnectionTest",
                         "-e", "towerOrigin", f"https://127.0.0.1:{self.https_port}",
                         "-e", "towerCa", ca, *extra,
                         "br.ufg.towerai.finalapp.test/androidx.test.runner.AndroidJUnitRunner")
            self.assertIn("OK (1 test)", result)

        code = self.service.new_pairing_code()
        if not peer:
            instrument(serial, towerPairingCode=code)
            return

        created = Queue()
        joined = Queue()
        create_room = self.service.create_room
        join_room = self.service.join

        def observe(action, observed):
            def process(*args, **kwargs):
                response = action(*args, **kwargs)
                observed.put(response)
                return response
            return process

        with (patch.object(self.service, "create_room", side_effect=observe(create_room, created)),
              patch.object(self.service, "join", side_effect=observe(join_room, joined)),
              ThreadPoolExecutor(max_workers=2) as pool):
            coordinator = pool.submit(instrument, serial, towerPairingCode=code,
                                      towerFinish="meeting" if meeting else "release")
            room = created.get(timeout=25)
            participant = pool.submit(instrument, peer, towerRole="PARTICIPANT",
                                      towerRoomId=room["room_id"], towerJoinKey=room["join_key"],
                                      towerFinish="meeting" if meeting else "revoke")
            member = joined.get(timeout=25)
            self.assertNotEqual(room["device_id"], member["device_id"])
            if meeting:
                self.run_meeting_adapter(room, coordinator, participant)
                return
            expected = {"tower-device-" + device["device_id"] for device in (room, member)}
            for _ in range(30):
                connections = json.loads(docker(*self.compose, "exec", "-T", "rabbitmq", "rabbitmqctl",
                                                "list_connections", "user", "vhost", "ssl", "auth_mechanism",
                                                "--formatter", "json"))
                observed = {entry["user"] for entry in connections if entry["vhost"] == room["vhost"]
                            and entry["ssl"] and entry["auth_mechanism"] == "EXTERNAL"}
                if observed == expected:
                    break
                time.sleep(.2)
            self.assertEqual(observed, expected)
            key = ec.generate_private_key(ec.SECP256R1())
            identity = self.authority.issue("tower-svc-orchestrator", key.public_key(), datetime.now(timezone.utc))
            files = self.write_credential("ta05-control", identity, key)
            with closing(open_connection("127.0.0.1", self.broker_port, room["vhost"], self.ca, files)) as conn:
                publisher(conn.channel())("tower.control.ex", f"room.{room['room_id']}.device.{room['device_id']}",
                                          b"ta05-finish", "ta05-finish")
            self.service.revoke(room["room_id"], member["device_id"])
            coordinator.result(timeout=15)
            participant.result(timeout=15)

    def run_meeting_adapter(self, room, coordinator, participant):
        control = RoomControl(Store(self.dsn))
        with ExitStack() as resources:
            resources.enter_context(control.store.session())
            connections = []
            for role in ("validator", "orchestrator"):
                key = ec.generate_private_key(ec.SECP256R1())
                cert = self.authority.issue(f"tower-svc-{role}", key.public_key(), datetime.now(timezone.utc))
                credential = self.write_credential(f"ta07-{role}", cert, key)
                conn = resources.enter_context(open_connection("127.0.0.1", self.broker_port,
                                                               room["vhost"], self.ca, credential))
                connections.append(conn)
            adapter = RoomBroker(control, room["room_id"], *connections)
            deadline = time.monotonic() + 50
            passive_seen = False
            while not (coordinator.done() and participant.done()) and time.monotonic() < deadline:
                adapter.step()
                passive_seen |= bool(control.monitors.get(room["room_id"]) and control.monitors[room["room_id"]].nodes)
                time.sleep(.025)
            try:
                coordinator.result(timeout=5)
                participant.result(timeout=5)
            except (AssertionError, TimeoutError) as failure:
                with control._connect() as db:
                    trace = db.execute(
                        """SELECT payload->>'room_version', payload->>'command', payload->>'status'
                           FROM outbox WHERE room_id=%s AND payload->>'command' <> 'RENEW_TOKEN'
                           ORDER BY sequence""", (room["room_id"],),
                    ).fetchall()
                raise AssertionError(f"Transições observadas antes da falha: {trace}") from failure
            self.assertTrue(passive_seen, "O APK observador deve produzir RMS/VAD sem publicar PCM")
            self.assertEqual(control.snapshot(room["room_id"])["state"], "FINALIZING")
            with control._connect() as db:
                rows = db.execute(
                    """SELECT t.turn_id, f.chunk_seq, f.sample_offset, f.byte_size, f.sha256, f.pcm,
                              t.cut_seq, t.durable_through
                       FROM audio_frames f JOIN speaking_turns t USING (turn_id) WHERE t.room_id=%s
                       ORDER BY t.token_version,f.chunk_seq""", (room["room_id"],),
                ).fetchall()
                replayed = db.execute(
                    """SELECT t.token_version FROM capture_gaps g JOIN speaking_turns t USING (turn_id)
                       WHERE t.room_id=%s AND g.disposition='RECOVERED'""", (room["room_id"],),
                ).fetchall()
            frames = {(turn, seq): (size, digest, pcm) for turn, seq, _, size, digest, pcm, _, _ in rows}
            self.assertEqual(len({turn for turn, *_ in rows}), 4)
            self.assertIn((2,), replayed)  # The disconnected participant replays the sealed tail on a new connection.
            self.assertTrue(any(size < 16000 for _, _, _, size, *_ in rows))
            for turn, seq, offset, size, digest, pcm, cut, through in rows:
                self.assertEqual(offset, seq * 8000)
                self.assertLessEqual(seq, cut)
                self.assertEqual(through, cut)
                self.assertEqual((size, digest), (len(pcm), sha256(pcm).hexdigest()))
            key = ec.generate_private_key(ec.SECP256R1())
            cert = self.authority.issue("tower-svc-stt", key.public_key(), datetime.now(timezone.utc))
            credential = self.write_credential("ta08-stt", cert, key)
            stt = resources.enter_context(open_connection("127.0.0.1", self.broker_port,
                                                          room["vhost"], self.ca, credential))
            channel = stt.channel()
            while True:
                method, properties, body = channel.basic_get("q.audio.chunks", auto_ack=False)
                if method is None:
                    break
                self.assertEqual(properties.content_type, "application/octet-stream")
                headers = properties.headers
                self.assertEqual(properties.message_id, headers["message_id"])
                self.assertEqual(frames.pop((headers["turn_id"], headers["chunk_seq"])),
                                 (len(body), headers["sha256"], body))
                channel.basic_ack(method.delivery_tag)
            self.assertEqual(frames, {})
