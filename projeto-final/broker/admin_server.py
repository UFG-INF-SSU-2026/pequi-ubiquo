"""Private mTLS boundary for one processing host to synchronize room permissions."""

import hmac
import json
import os
import re
import ssl
import subprocess
import tempfile
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from uuid import uuid4

from topologia import definitions


MODULE = Path(__file__).resolve().parent
ROOM_OR_DEVICE_ID = re.compile(r"[0-9a-f]{32}")


class RabbitAdmin:
    def __init__(self, compose=("docker", "compose"), directory=MODULE):
        self.compose = compose
        self.directory = directory
        self.lock = Lock()

    def _run(self, *args, check=True):
        return subprocess.run(
            [*self.compose, *args], cwd=self.directory, capture_output=True,
            text=True, encoding="utf-8", timeout=25, check=check,
        ).stdout

    def _ctl(self, *args):
        return self._run("exec", "-T", "rabbitmq", "rabbitmqctl", *args)

    def sync(self, room_id, device_ids, revoked_device_ids):
        with self.lock:
            if revoked_device_ids:
                users = json.loads(self._ctl("list_users", "--formatter", "json"))
                present = {user["user"] for user in users}
                for device in revoked_device_ids:
                    username = "tower-device-" + device
                    if username in present:
                        self._ctl("delete_user", username)
            if not device_ids:
                return
            container_path = f"/tmp/tower-ingress-{uuid4().hex}.json"
            with tempfile.TemporaryDirectory(prefix="tower-broker-admin-") as directory:
                source = Path(directory) / "definitions.json"
                source.write_text(json.dumps(definitions(room_id, device_ids)), encoding="ascii")
                self._run("cp", str(source), f"rabbitmq:{container_path}")
                try:
                    self._ctl("import_definitions", container_path)
                finally:
                    self._run("exec", "-T", "rabbitmq", "rm", "-f", container_path, check=False)


def parse_sync(payload):
    if not isinstance(payload, dict):
        raise ValueError
    room_id = payload["room_id"]
    device_ids = payload["device_ids"]
    revoked = payload["revoked_device_ids"]
    if not isinstance(device_ids, list) or not isinstance(revoked, list):
        raise ValueError
    identifiers = [room_id, *device_ids, *revoked]
    if any(not isinstance(item, str) or not ROOM_OR_DEVICE_ID.fullmatch(item) for item in identifiers):
        raise ValueError
    if len(set(identifiers[1:])) != len(identifiers) - 1:
        raise ValueError
    return room_id, device_ids, revoked


class AdminHandler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        peer = self.connection.getpeercert(binary_form=True)
        if not peer or not hmac.compare_digest(sha256(peer).hexdigest(), self.server.processing_fingerprint):
            self.send_error(403)
            return
        if self.path != "/v1/rooms/sync":
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 16_384 or self.headers.get_content_type() != "application/json":
                raise ValueError
            arguments = parse_sync(json.loads(self.rfile.read(length)))
        except (ValueError, KeyError, UnicodeError):
            self.send_error(400)
            return
        try:
            self.server.admin.sync(*arguments)
        except (OSError, subprocess.SubprocessError, ValueError):
            self.send_error(503)
            return
        self.send_response(204)
        self.end_headers()


class AdminServer(ThreadingHTTPServer):
    def __init__(self, address, tls, processing_fingerprint, admin):
        if not re.fullmatch(r"[0-9a-f]{64}", processing_fingerprint):
            raise ValueError("Configure o SHA-256 do certificado administrativo do processamento")
        self.tls = tls
        self.processing_fingerprint = processing_fingerprint
        self.admin = admin
        super().__init__(address, AdminHandler)

    def process_request_thread(self, request, client_address):
        try:
            request.settimeout(10)
            secure = self.tls.wrap_socket(request, server_side=True)
        except OSError:
            self.shutdown_request(request)
            return
        super().process_request_thread(secure, client_address)

    def handle_error(self, request, client_address):
        # TLS rejection is expected for an unauthorized client.
        pass


def main():
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.minimum_version = ssl.TLSVersion.TLSv1_2
    tls.load_cert_chain(os.environ["TOWER_BROKER_ADMIN_CERT"], os.environ["TOWER_BROKER_ADMIN_KEY"])
    tls.load_verify_locations(cafile=os.environ["TOWER_BROKER_ADMIN_CA"])
    tls.verify_mode = ssl.CERT_REQUIRED
    address = (os.environ.get("TOWER_BROKER_ADMIN_BIND", "127.0.0.1"),
               int(os.environ.get("TOWER_BROKER_ADMIN_PORT", "8444")))
    with AdminServer(address, tls, os.environ["TOWER_PROCESSING_CERT_SHA256"].lower(), RabbitAdmin()) as server:
        print(f"Broker pronto. AMQPS em {address[0]}:{os.environ.get('TOWER_AMQPS_PORT', '5671')}. "
              f"Administração mTLS na porta {server.server_port}.", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
