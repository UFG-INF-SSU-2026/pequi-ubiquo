import base64
import json
import os
import shutil
import secrets
import ssl
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timezone
from http.client import HTTPSConnection
from pathlib import Path
from threading import Thread
from uuid import uuid4

import pika
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

from broker_client import open_connection, publisher
from certificate_fixture import client_csr, server_credential, test_authority
from postgres_fixture import PostgresFixture, docker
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
        android = [
            os.environ.get("TOWER_ADB", "adb"), "-s", os.environ["TOWER_ANDROID_TEST_SERIAL"],
        ]

        def adb(*args):
            completed = subprocess.run([*android, *args], text=True, capture_output=True, timeout=90)
            if completed.returncode:
                raise RuntimeError(completed.stdout + completed.stderr)
            return completed.stdout

        for port in (self.https_port, self.broker_port):
            tcp = f"tcp:{port}"
            adb("reverse", tcp, tcp)
            self.addCleanup(adb, "reverse", "--remove", tcp)
        ca = base64.b64encode(self.ca.read_bytes()).decode("ascii")
        result = adb(
            "shell", "am", "instrument", "-w",
            "-e", "class", "br.ufg.towerai.IngressConnectionTest",
            "-e", "towerOrigin", f"https://127.0.0.1:{self.https_port}",
            "-e", "towerCa", ca, "-e", "towerPairingCode", self.service.new_pairing_code(),
            "br.ufg.towerai.finalapp.test/androidx.test.runner.AndroidJUnitRunner",
        )
        self.assertIn("OK (1 test)", result)
