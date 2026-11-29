"""Valida a configuração e verifica os dois serviços de ensaio do TF-01."""

import argparse
from http.client import HTTPException, HTTPSConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import socket
from socketserver import BaseRequestHandler, TCPServer
import ssl
import sys
from urllib.parse import urlsplit


DOCS = Path(__file__).resolve().parent
EXAMPLE = DOCS.parent / "ambiente.exemplo.json"
CONTRACTS = DOCS / "dears" / "contratos"
HEALTH = b"tower-ai-tf01-processamento\n"
BROKER = b"tower-ai-tf01-broker\n"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def endpoint(value, scheme):
    address = urlsplit(value)
    if (
        address.scheme != scheme
        or not address.hostname
        or not address.port
        or address.username is not None
        or address.password is not None
        or address.path not in ("", "/")
        or address.query
        or address.fragment
        or any(char.isspace() for char in value)
    ):
        raise ValueError(f"Informe a origem {scheme.upper()} com host e porta explícitos.")
    return address.hostname.rstrip("."), address.port


def read_environment(path):
    data = read_json(path)
    processing = data["processamento"]
    https = endpoint(processing["https"], "https")
    broker = data["broker"]
    amqps = endpoint(broker["amqps"], "amqps")
    if https[0] == amqps[0]:
        raise ValueError("Processamento e broker precisam de endereços distintos.")
    if "administracao_https" in broker:
        admin = endpoint(broker["administracao_https"], "https")
        if admin[0] != amqps[0] or admin[1] == amqps[1]:
            raise ValueError("A administração HTTPS usa o host do broker e uma porta distinta do AMQPS.")
    if processing["postgresql_host"] not in ("127.0.0.1", "::1", "localhost"):
        raise ValueError("O exemplo deve manter o PostgreSQL na interface local do processamento.")
    database_port = processing["postgresql_porta"]
    if type(database_port) is not int or not 1 <= database_port <= 65535:
        raise ValueError("Porta do PostgreSQL inválida.")

    openapi = read_json(CONTRACTS / "tower-ai-ingresso-openapi-v2-3-proposta.json")
    asyncapi = read_json(CONTRACTS / "tower-ai-eventos-asyncapi-v2-3-proposta.json")
    versions = data["contratos"]
    if any(contract["info"]["version"] != versions["versao"] for contract in (openapi, asyncapi)):
        raise ValueError("A versão de contrato diverge dos rascunhos locais.")
    messages = asyncapi["components"]["messages"]
    envelope = messages["RoomCommand"]["payload"]["properties"]["schema_version"]["enum"]
    if versions["envelope_amqp"] not in envelope:
        raise ValueError("A versão de envelope diverge do contrato AsyncAPI.")
    profile_fields = {"given_name", "family_name"}
    schemas = openapi["components"]["schemas"]
    for form in ("CoordinatorPairing", "CreateRoom", "JoinRequest"):
        if not profile_fields <= set(schemas[form]["required"]):
            raise ValueError(f"O contrato {form} deve exigir os dois campos do perfil.")
    return {"processamento": https, "broker": amqps}


class ProcessingProbe(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/saude-tf01":
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(HEALTH)))
        self.end_headers()
        self.wfile.write(HEALTH)


class BrokerProbe(BaseRequestHandler):
    def handle(self):
        self.request.sendall(BROKER)


def test_server(role, listen, certificate, key):
    server_type, handler = (
        (HTTPServer, ProcessingProbe) if role == "processamento" else (TCPServer, BrokerProbe)
    )
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(certificate, key)
    server = server_type(listen, handler)
    try:
        server.socket = context.wrap_socket(server.socket, server_side=True)
    except Exception:
        server.server_close()
        raise
    return server


def probe(endpoints, ca):
    context = ssl.create_default_context(cafile=ca)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    https_host, https_port = endpoints["processamento"]
    connection = HTTPSConnection(https_host, https_port, timeout=5, context=context)
    try:
        connection.request("GET", "/saude-tf01")
        response = connection.getresponse()
        if response.status != 200 or response.read(len(HEALTH) + 1) != HEALTH:
            raise ValueError("O HTTPS não retornou a identificação esperada do simulador.")
    finally:
        connection.close()

    broker_host, broker_port = endpoints["broker"]
    with socket.create_connection((broker_host, broker_port), timeout=5) as connection:
        with context.wrap_socket(connection, server_hostname=broker_host) as secured:
            with secured.makefile("rb") as stream:
                if stream.readline(len(BROKER) + 1) != BROKER:
                    raise ValueError("A porta TLS do broker não identificou o simulador.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=EXAMPLE)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("validar", help="verificação estática, sem acessar a rede")
    serve = commands.add_parser("servir", help="inicia um serviço de teste com certificado")
    serve.add_argument("role", choices=("processamento", "broker"))
    serve.add_argument("--bind", required=True, help="endereço local para o simulador")
    serve.add_argument("--cert", required=True)
    serve.add_argument("--key", required=True)
    connect = commands.add_parser("sondar", help="verifica identidade e resposta dos dois simuladores")
    connect.add_argument("--ca", required=True)
    args = parser.parse_args()

    try:
        endpoints = read_environment(args.config)
        if args.command == "servir":
            _, port = endpoints[args.role]
            with test_server(args.role, (args.bind, port), args.cert, args.key) as server:
                print(f"Simulador {args.role} em {args.bind}:{port}.", flush=True)
                server.serve_forever()
        elif args.command == "sondar":
            probe(endpoints, args.ca)
            print("HTTPS de teste e TLS na porta do broker responderam com a identidade esperada.")
        else:
            print("Configuração válida: hosts distintos, PostgreSQL local e contratos v2.3 compatíveis.")
    except KeyboardInterrupt:
        return 0
    except (OSError, ValueError, KeyError, TypeError, HTTPException) as error:
        print(f"Falha na checagem: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
