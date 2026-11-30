import base64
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
from datetime import datetime, timezone
from hashlib import sha256
from http.client import HTTPSConnection
from pathlib import Path
from queue import Queue
from threading import Thread
from unittest.mock import patch
from uuid import uuid4

import pika
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

from broker_client import open_connection, publisher
from certificate_fixture import client_csr, server_credential, test_authority
from postgres_fixture import PostgresFixture, docker
from tower_control.control import RoomControl
from tower_control.worker import RoomBroker
from tower_persistence.store import Store
from tower_ingress.credentials import fingerprint_pem, pem
from tower_ingress.httpd import BrokerControl, IngressServer
from tower_ingress.service import Ingress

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
            while not (coordinator.done() and participant.done()) and time.monotonic() < deadline:
                adapter.step()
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
