"""Ponto de entrada dos pacotes de bancada do Tower AI."""

import argparse
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
from ipaddress import IPv4Address
import json
import os
from pathlib import Path
import secrets
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.parse import urlsplit
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get("TOWER_ALPHA_DATA", ROOT / "dados")).resolve()
CONFIG = DATA / "config"
BROKER = (ROOT / "admin_server.py").is_file()
COMPOSE = ("docker", "compose", "-p", "tower-alpha-broker" if BROKER else "tower-alpha-processamento")
BROKER_FILES = ("ca.crt", "server.crt", "server.key", "broker.json")


def private_write(path, value):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stream:
        stream.write(value)


def create_identity(directory, processing_ip, broker_ip, postgres_port, web_origin=None):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
    from tower_ingress.credentials import Authority

    now = datetime.now(timezone.utc)
    ca_key = ec.generate_private_key(ec.SECP256R1())
    ca_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Tower AI Alpha local")])

    def base(name, key):
        return (x509.CertificateBuilder().subject_name(name).issuer_name(ca_name)
                .public_key(key.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(now - timedelta(minutes=5)).not_valid_after(now + timedelta(days=90)))

    ca = (base(ca_name, ca_key).add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
          .add_extension(x509.KeyUsage(True, False, False, False, False, True, True, None, None), critical=True)
          .add_extension(x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()), critical=False)
          .sign(ca_key, hashes.SHA256()))

    def write_pair(folder, name, cert, key):
        private_write(folder / (name + ".crt"), cert.public_bytes(serialization.Encoding.PEM))
        private_write(folder / (name + ".key"), key.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))

    def identity(folder, filename, hostname, ip=None):
        key = ec.generate_private_key(ec.SECP256R1())
        subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, hostname)])
        builder = (base(subject, key).add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
                   .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()), critical=False)
                   .add_extension(x509.ExtendedKeyUsage([
                       ExtendedKeyUsageOID.SERVER_AUTH if ip is not None else ExtendedKeyUsageOID.CLIENT_AUTH
                   ]), critical=False))
        if ip is not None:
            builder = builder.add_extension(x509.SubjectAlternativeName([x509.IPAddress(ip)]), critical=False)
        cert = builder.sign(ca_key, hashes.SHA256())
        write_pair(folder, filename, cert, key)
        return cert

    write_pair(directory, "ca", ca, ca_key)
    identity(directory, "ingresso", "Tower AI Ingresso", processing_ip)
    client = identity(directory, "processing-admin", "tower-alpha-processing-admin")
    for role in ("validator", "orchestrator", "stt", "intent", "minutes"):
        identity(directory, role, f"tower-svc-{role}")
    Authority.from_pem(directory / "ca.crt", directory / "ca.key")
    private_write(directory / "ingress.secret", secrets.token_bytes(32))
    private_write(directory / "app-password", secrets.token_hex(32).encode("ascii"))
    private_write(directory / "postgres-password", secrets.token_hex(32).encode("ascii"))
    private_write(directory / "processing.json", json.dumps({
        "processing_ip": str(processing_ip), "broker_ip": str(broker_ip), "postgres_port": postgres_port,
        "web_origin": web_origin or f"http://{processing_ip}:8780",
    }).encode("ascii"))
    with TemporaryDirectory(dir=DATA) as temporary:
        broker = Path(temporary)
        identity(broker, "server", "Tower AI Broker", broker_ip)
        private_write(broker / "ca.crt", (directory / "ca.crt").read_bytes())
        private_write(broker / "broker.json", json.dumps({
            "broker_ip": str(broker_ip), "fingerprint": client.fingerprint(hashes.SHA256()).hex(),
        }).encode("ascii"))
        with ZipFile(directory / "config-broker.zip", "x") as archive:
            for name in BROKER_FILES:
                archive.write(broker / name, name)
        (directory / "config-broker.zip").chmod(0o600)


def catalog_origin(value, processing_ip):
    value = value or f"http://{processing_ip}:8780"
    endpoint = urlsplit(value if "://" in value else f"http://{value}")
    if (endpoint.scheme not in {"http", "https"} or not endpoint.hostname or endpoint.username is not None
            or endpoint.query or endpoint.fragment or endpoint.path not in {"", "/"}):
        raise ValueError("Informe um endereço HTTP ou HTTPS válido para o catálogo")
    port = endpoint.port if endpoint.port is not None else (8780 if endpoint.scheme == "http" else 443)
    if not 1 <= port <= 65535:
        raise ValueError("Porta inválida para o catálogo")
    host = f"[{endpoint.hostname}]" if ":" in endpoint.hostname else endpoint.hostname
    return f"{endpoint.scheme}://{host}:{port}"


def configure(args):
    DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
    if CONFIG.exists():
        raise ValueError(f"Já configurado em {CONFIG}")
    with TemporaryDirectory(dir=DATA) as temporary:
        candidate = Path(temporary) / "config"
        candidate.mkdir(mode=0o700)
        if BROKER:
            certs = candidate / "certificados"
            certs.mkdir()
            certs.chmod(0o755)
            with ZipFile(args.arquivo) as archive:
                for name in BROKER_FILES:
                    target = candidate / name if name == "broker.json" else certs / name
                    private_write(target, archive.read(name))
                    if name != "broker.json":
                        # Permite a leitura pelo usuário do RabbitMQ dentro do bind mount.
                        target.chmod(0o644)
            data = json.loads((candidate / "broker.json").read_bytes())
            IPv4Address(data["broker_ip"])
            if len(bytes.fromhex(data["fingerprint"])) != 32:
                raise ValueError("Impressão digital administrativa inválida")
        else:
            if not 1 <= args.porta_postgres <= 65535:
                raise ValueError("Porta PostgreSQL inválida")
            guided = args.processamento is None or args.broker is None
            processing_ip = args.processamento or IPv4Address(input("Endereço IPv4 do processamento: ").strip())
            web = args.web
            if guided and web is None:
                web = input(f"Endereço da aplicação web [http://{processing_ip}:8780]: ").strip()
            broker_ip = args.broker or IPv4Address(input("Endereço IPv4 do broker: ").strip())
            create_identity(candidate, processing_ip, broker_ip, args.porta_postgres, catalog_origin(web, processing_ip))
        candidate.rename(CONFIG)
    if BROKER:
        print(f"Configuração importada em {CONFIG}.")
    else:
        print(f"Copie {CONFIG / 'config-broker.zip'} somente para o computador do broker.")
        print(f"Copie o certificado público {CONFIG / 'ca.crt'} para o Android.")


def environment():
    settings = json.loads((CONFIG / ("broker.json" if BROKER else "processing.json")).read_bytes())
    broker_ip = settings["broker_ip"]
    if BROKER:
        tls = CONFIG / "certificados"
        return {**os.environ, "COMPOSE_PROJECT_NAME": COMPOSE[-1], "TOWER_AMQPS_BIND": broker_ip,
                "TOWER_AMQPS_PORT": "5671", "TOWER_BROKER_CERT_DIR": tls.as_posix(),
                "TOWER_BROKER_ADMIN_BIND": broker_ip, "TOWER_BROKER_ADMIN_PORT": "8444",
                "TOWER_BROKER_ADMIN_CERT": str(tls / "server.crt"), "TOWER_BROKER_ADMIN_KEY": str(tls / "server.key"),
                "TOWER_BROKER_ADMIN_CA": str(tls / "ca.crt"), "TOWER_PROCESSING_CERT_SHA256": settings["fingerprint"]}
    password = (CONFIG / "app-password").read_text(encoding="ascii")
    web_url = catalog_origin(settings.get("web_origin"), settings["processing_ip"])
    web = urlsplit(web_url)
    result = {**os.environ, "TOWER_POSTGRES_PORT": str(settings["postgres_port"]),
              "TOWER_POSTGRES_PASSWORD_FILE": (CONFIG / "postgres-password").as_posix(),
              "TOWER_DATABASE_URL": f"postgresql://tower_app:{password}@127.0.0.1:{settings['postgres_port']}/tower",
              "TOWER_AMQPS_URI": f"amqps://{broker_ip}:5671", "TOWER_BROKER_ADMIN_URL": f"https://{broker_ip}:8444",
              "TOWER_HTTPS_BIND": settings["processing_ip"], "TOWER_HTTPS_PORT": "8443",
              "TOWER_WEB_ORIGIN": web_url, "TOWER_WEB_BIND": web.hostname, "TOWER_WEB_PORT": str(web.port),
              "TOWER_MINUTES_DIR": str(DATA / "atas"), "TOWER_ISSUER_CHAIN": str(CONFIG / "ca.crt"),
              "TOWER_ISSUER_KEY": str(CONFIG / "ca.key"), "TOWER_INGRESS_SECRET": str(CONFIG / "ingress.secret")}
    for name in ("AMQP_CA", "HTTPS_CLIENT_CA", "BROKER_ADMIN_CA"):
        result["TOWER_" + name] = str(CONFIG / "ca.crt")
    for prefix, identity in (("HTTPS", "ingresso"), ("PROCESSING_ADMIN", "processing-admin"),
                             ("VALIDATOR", "validator"), ("ORCHESTRATOR", "orchestrator"),
                             ("STT", "stt"), ("INTENT", "intent"), ("MINUTES", "minutes")):
        result[f"TOWER_{prefix}_CERT"] = str(CONFIG / (identity + ".crt"))
        result[f"TOWER_{prefix}_KEY"] = str(CONFIG / (identity + ".key"))
    return result


def run(command, env):
    subprocess.run(command, cwd=ROOT, env=env, check=True)


def prepare_database(env):
    import psycopg
    from psycopg import sql

    password = (CONFIG / "postgres-password").read_text(encoding="ascii")
    app_password = (CONFIG / "app-password").read_text(encoding="ascii")
    with psycopg.connect(host="127.0.0.1", port=env["TOWER_POSTGRES_PORT"], user="postgres",
                         password=password, dbname="tower", connect_timeout=5) as connection:
        connection.execute("SELECT pg_advisory_xact_lock(28490311)")
        if not connection.execute("SELECT 1 FROM pg_roles WHERE rolname='tower_app'").fetchone():
            connection.execute(sql.SQL("CREATE ROLE tower_app LOGIN PASSWORD {}").format(sql.Literal(app_password)))
        connection.execute("ALTER DATABASE tower OWNER TO tower_app")
    run((sys.executable, "-B", "-m", "tower_persistence.migrate"), env)


def prepare_dependencies(with_models):
    import venv

    DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
    environment_dir = DATA / "venv"
    interpreter = environment_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not interpreter.is_file():
        venv.create(environment_dir, with_pip=True)
    requirements = ["requirements.txt", "requirements-amqp.txt"]
    if with_models:
        requirements.extend(("requirements-stt.txt", "requirements-minutes.txt"))
    arguments = [argument for file in requirements for argument in ("-r", str(ROOT / file))]
    subprocess.run([str(interpreter), "-m", "pip", "install", "--disable-pip-version-check", *arguments], check=True)


def serve(commands, env):
    with ExitStack() as stack:
        processes = []
        for name, *command in commands:
            child = subprocess.Popen((sys.executable, "-B", *command), cwd=ROOT, env=env)
            stack.callback(stop_child, child)
            processes.append((name, child))
        while True:
            for name, child in processes:
                status = child.poll()
                if status is not None:
                    raise RuntimeError(f"{name} encerrou com código {status}")
            time.sleep(0.5)


def stop_child(child):
    if child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()


def main():
    parser = argparse.ArgumentParser(description="Tower AI 0.2.0-alpha.3")
    commands = parser.add_subparsers(dest="command", required=True)
    configuration = commands.add_parser("configurar")
    start = commands.add_parser("subir")
    commands.add_parser("parar")
    if BROKER:
        configuration.add_argument("arquivo", type=Path)
    else:
        if (ROOT / "sala_local.py").is_file():
            local = commands.add_parser("sala-local", help="prepara e inicia os dois serviços neste PC")
            local.add_argument("--ip", type=IPv4Address, help="IPv4 deste PC, se a detecção automática não servir")
            local.add_argument("--captura-apenas", action="store_true", help="ensaio de captura sem gerar ata")
        dependencies = commands.add_parser("preparar")
        dependencies.add_argument("--ia", action="store_true")
        configuration.add_argument("--processamento", type=IPv4Address)
        configuration.add_argument("--broker", type=IPv4Address)
        configuration.add_argument("--web", metavar="URL", help="endereço do catálogo de atas")
        configuration.add_argument("--porta-postgres", type=int, default=55432)
        start.add_argument("--whisper", type=Path)
        start.add_argument("--dispositivo", choices=("cpu", "cuda"), default="cpu")
        start.add_argument("--qwen", metavar="URL")
        start.add_argument("--intencoes-legadas", action="store_true", help="ativa comandos em salas anteriores à v3")
        commands.add_parser("parear")
        commands.add_parser("atas")
        commands.add_parser("web", help="abre o catálogo das atas na rede local")
    args = parser.parse_args()
    if args.command == "sala-local":
        from sala_local import start_local_room

        start_local_room(args.ip, args.captura_apenas)
        return
    if args.command == "preparar":
        prepare_dependencies(args.ia)
        return
    if args.command == "configurar":
        configure(args)
        return
    env = environment()
    if args.command == "parar":
        run((*COMPOSE, "stop"), env)
        return
    if args.command in {"parear", "atas"}:
        command = ("tower_ingress.httpd", "pair") if args.command == "parear" else ("tower_minutes.local",)
        run((sys.executable, "-B", "-m", *command), env)
        return
    if args.command == "web":
        run((sys.executable, "-B", "-m", "tower_minutes.web"), env)
        return
    if not BROKER:
        if args.whisper:
            env.update(TOWER_STT_MODEL_PATH=str(args.whisper.resolve(strict=True)), TOWER_STT_DEVICE=args.dispositivo)
        if args.qwen:
            qwen = urlsplit(args.qwen)
            if qwen.scheme != "http" or qwen.hostname not in {"127.0.0.1", "localhost"} or qwen.username:
                raise ValueError("Informe a origem HTTP de loopback do servidor Qwen")
            env.update(TOWER_MINUTES_MODEL_URL=args.qwen, TOWER_INTENT_MODEL_URL=args.qwen)
    run((*COMPOSE, "up", "-d", "--wait"), env)
    if BROKER:
        serve((("Administração do broker", "admin_server.py"),), env)
    else:
        prepare_database(env)
        workers = [("Ingresso", "-m", "tower_ingress.httpd", "serve"), ("Controle", "-m", "tower_control.worker")]
        if args.intencoes_legadas:
            workers.append(("Intenções legadas", "-m", "tower_intent.worker"))
        if args.whisper:
            workers.append(("Whisper", "-m", "tower_stt.worker"))
        if args.qwen:
            workers.append(("Atas", "-m", "tower_minutes.worker"))
        web = urlsplit(env["TOWER_WEB_ORIGIN"])
        if web.scheme == "http" and web.hostname in {env["TOWER_HTTPS_BIND"], "127.0.0.1", "localhost"}:
            workers.append(("Catálogo de atas", "-m", "tower_minutes.web"))
        print(f"Catálogo de atas em {env['TOWER_WEB_ORIGIN']}/.", flush=True)
        print(f"Ingresso em https://{env['TOWER_HTTPS_BIND']}:8443.", flush=True)
        serve(workers, env)


if __name__ == "__main__":
    def interrupt(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupt)
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, interrupt)
    try:
        main()
    except KeyboardInterrupt:
        pass
    except EOFError:
        sys.exit("Informe --processamento, --web e --broker ao configurar sem terminal interativo.")
    except (OSError, ValueError, RuntimeError, KeyError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
