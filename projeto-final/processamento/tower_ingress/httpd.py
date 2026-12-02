import argparse
import json
import os
import re
import ssl
from collections import OrderedDict
from hashlib import sha256
from http.client import HTTPSConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event, Lock, Thread
from time import monotonic
from urllib.parse import urlsplit
from uuid import uuid4

import psycopg

from tower_persistence.profile import Profile

from .credentials import Authority, parse_csr
from .service import Ingress, Rejected


JOIN_PATH = re.compile(r"/v2/rooms/([0-9a-f]{32})/join")
SENSOR_PATHS = {"/v3/host/pair", "/v3/rooms", "/v3/rooms/join"}


class BrokerControl:
    def __init__(self, url, ca, certificate, key):
        endpoint = urlsplit(url)
        if endpoint.scheme != "https" or not endpoint.hostname or endpoint.username or endpoint.query or endpoint.fragment:
            raise ValueError("A administração do RabbitMQ exige um endereço HTTPS")
        if endpoint.path not in ("", "/"):
            raise ValueError("Informe a origem HTTPS do serviço de administração")
        self.host = endpoint.hostname
        self.port = endpoint.port or 443
        self.context = ssl.create_default_context(cafile=ca)
        self.context.minimum_version = ssl.TLSVersion.TLSv1_2
        self.context.load_cert_chain(certificate, key)

    def __call__(self, change):
        connection = HTTPSConnection(self.host, self.port, context=self.context, timeout=25)
        try:
            connection.request("POST", "/v1/rooms/sync", json.dumps(change),
                               {"Content-Type": "application/json"})
            with connection.getresponse() as result:
                if result.status != 204:
                    raise RuntimeError("Broker recusou sincronização")
        except HTTPException as error:
            raise RuntimeError("Resposta inválida do serviço de administração") from error
        finally:
            connection.close()


def required_text(data, field, limit):
    value = data.get(field)
    if not isinstance(value, str) or not 1 <= len(value) <= limit or not value.strip():
        raise ValueError(field)
    return value


def short_code(data, field):
    value = required_text(data, field, 6)
    if not re.fullmatch(r"[0-9]{6}", value):
        raise ValueError(field)
    return value


class IngressHandler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def _respond(self, status, body):
        result = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(result)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(result)

    def do_POST(self):
        correlation = uuid4().hex
        try:
            response = self._dispatch()
        except Rejected as error:
            self._respond(error.status, {"code": error.code, "correlation_id": correlation})
        except (ValueError, UnicodeError):
            self._respond(400, {"code": "INVALID_REQUEST", "correlation_id": correlation})
        except psycopg.Error:
            self._respond(503, {"code": "STORE_UNAVAILABLE", "correlation_id": correlation})
        else:
            self._respond(201, response)

    def _dispatch(self):
        join = JOIN_PATH.fullmatch(self.path)
        sensor = self.path in SENSOR_PATHS
        if not sensor and self.path not in ("/v2/coordinator/pairing/redeem", "/v2/rooms") and not join:
            raise Rejected(404, "ROUTE_UNKNOWN")
        length = int(self.headers.get("Content-Length", "0"))
        if not 0 < length <= 32_768 or self.headers.get_content_type() != "application/json":
            raise ValueError("Corpo inválido")
        data = json.loads(self.rfile.read(length))
        if not isinstance(data, dict):
            raise ValueError("Esperado um objeto JSON")
        profile = None if sensor else Profile(
            required_text(data, "given_name", 200), required_text(data, "family_name", 200),
        )
        key = parse_csr(required_text(data, "csr_pem", 16_384))
        service = self.server.ingress
        if self.path == "/v2/coordinator/pairing/redeem":
            return service.redeem(required_text(data, "pairing_code", 64), profile, key)
        if self.path == "/v3/host/pair":
            return service.redeem(short_code(data, "pairing_code"), None, key)
        request_id = required_text({"id": self.headers.get("Idempotency-Key")}, "id", 128)
        if data.get("capture_notice_acknowledged") is not True:
            raise ValueError("Ciência de captação obrigatória")
        if join:
            return service.join(join[1], required_text(data, "join_key", 64), request_id, profile, key)
        if self.path == "/v3/rooms/join":
            self.server.reserve_join_attempt(self.client_address[0])
            return service.join_by_code(short_code(data, "join_code"), request_id, key)
        peer = self.connection.getpeercert(binary_form=True)
        title = required_text(data, "title", 200) if "title" in data else None
        duration = data.get("duration_seconds") if sensor else None
        if sensor and "duration_seconds" in data and (type(duration) is not int or not 1 <= duration <= 2**31 - 1):
            raise ValueError("duration_seconds")
        return service.create_room(sha256(peer).hexdigest() if peer else None, request_id, profile, key, title,
                                   duration=duration)


class IngressServer(ThreadingHTTPServer):
    def __init__(self, address, tls, ingress):
        self.tls = tls
        self.ingress = ingress
        self.join_attempts = OrderedDict()
        self.join_lock = Lock()
        super().__init__(address, IngressHandler)

    def reserve_join_attempt(self, address):
        now = monotonic()
        with self.join_lock:
            start, count = self.join_attempts.get(address, (now, 0))
            if now - start >= 60:
                start, count = now, 0
            if count >= 20:
                raise Rejected(429, "JOIN_THROTTLED")
            self.join_attempts[address] = start, count + 1
            self.join_attempts.move_to_end(address)
            if len(self.join_attempts) > 4096:
                self.join_attempts.popitem(last=False)

    def process_request_thread(self, request, client_address):
        try:
            request.settimeout(10)
            secure = self.tls.wrap_socket(request, server_side=True)
        except OSError:
            self.shutdown_request(request)
            return
        super().process_request_thread(secure, client_address)

    def handle_error(self, request, client_address):
        # Tracebacks from a network client can include identifiers and request context.
        pass


def load_service():
    amqps = urlsplit(os.environ["TOWER_AMQPS_URI"])
    if amqps.scheme != "amqps" or not amqps.hostname or amqps.username or amqps.password:
        raise ValueError("Configure a origem AMQPS sem credenciais")
    return Ingress(
        os.environ["TOWER_DATABASE_URL"], Path(os.environ["TOWER_INGRESS_SECRET"]).read_bytes(),
        Authority.from_pem(Path(os.environ["TOWER_ISSUER_CHAIN"]), Path(os.environ["TOWER_ISSUER_KEY"])),
        BrokerControl(os.environ["TOWER_BROKER_ADMIN_URL"], os.environ["TOWER_BROKER_ADMIN_CA"],
                      os.environ["TOWER_PROCESSING_ADMIN_CERT"], os.environ["TOWER_PROCESSING_ADMIN_KEY"]),
        amqps.geturl(), multichannel=os.environ.get("TOWER_MULTICHANNEL") == "1",
        capture_block_seconds=int(os.environ.get("TOWER_CAPTURE_BLOCK_SECONDS", "6")),
    )


def main():
    parser = argparse.ArgumentParser(description="Serviço Tower AI de pareamento e ingresso local")
    parser.add_argument("command", choices=("serve", "pair", "revoke"))
    parser.add_argument("ids", nargs="*")
    args = parser.parse_args()
    service = load_service()
    if args.command == "pair":
        if args.ids:
            parser.error("O comando pair não recebe argumentos")
        print(service.new_pairing_code())
        return
    if args.command == "revoke":
        if len(args.ids) != 2 or any(not re.fullmatch(r"[0-9a-f]{32}", identifier) for identifier in args.ids):
            parser.error("Informe os identificadores da sala e do dispositivo")
        service.revoke(*args.ids)
        return
    if args.ids:
        parser.error("O comando serve não recebe argumentos")
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.minimum_version = ssl.TLSVersion.TLSv1_2
    tls.load_cert_chain(os.environ["TOWER_HTTPS_CERT"], os.environ["TOWER_HTTPS_KEY"])
    tls.load_verify_locations(cafile=os.environ["TOWER_HTTPS_CLIENT_CA"])
    tls.verify_mode = ssl.CERT_OPTIONAL
    address = (os.environ.get("TOWER_HTTPS_BIND", "127.0.0.1"),
               int(os.environ.get("TOWER_HTTPS_PORT", "8443")))
    with IngressServer(address, tls, service) as server:
        stopping = Event()

        def reconcile():
            while not stopping.is_set():
                try:
                    service.reconcile_revocations()
                except psycopg.Error:
                    pass
                stopping.wait(5)

        worker = Thread(target=reconcile, daemon=True)
        worker.start()
        try:
            server.serve_forever()
        finally:
            stopping.set()


if __name__ == "__main__":
    main()
