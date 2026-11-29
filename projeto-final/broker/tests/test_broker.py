import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from uuid import uuid4

from topologia import definitions


BROKER = Path(__file__).resolve().parents[1]
PROCESSING = BROKER.parent / "processamento"
WHEELS = BROKER.parent / "dados" / "wheelhouse"


def run(*args, **kwargs):
    result = subprocess.run(args, text=True, capture_output=True, timeout=120, **kwargs)
    if result.returncode:
        raise RuntimeError(f"{args[0]} falhou ({result.returncode})\n{result.stdout}{result.stderr}")
    return result.stdout.strip()


def make_certs(directory):
    openssl = os.environ.get("TOWER_OPENSSL") or shutil.which("openssl")
    if not openssl:
        raise RuntimeError("Defina TOWER_OPENSSL com o caminho do executável OpenSSL")

    def command(*args):
        return run(openssl, *args, cwd=directory)

    for ca in ("ca", "other_ca"):
        command("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2",
                "-keyout", f"{ca}.key", "-out", f"{ca}.crt", "-subj", f"/CN=Tower TA03 {ca}",
                "-addext", "basicConstraints=critical,CA:TRUE",
                "-addext", "keyUsage=critical,keyCertSign,cRLSign")

    identities = {
        "server": "tower-broker",
        "phone_a": "tower-device-phone_a",
        "phone_b": "tower-device-phone_b",
        "svc-validator": "tower-svc-validator",
        "svc-orchestrator": "tower-svc-orchestrator",
        "unregistered": "tower-device-unregistered",
        "untrusted": "tower-device-phone_a",
    }
    for serial, (filename, cn) in enumerate(identities.items(), start=1):
        ca = "other_ca" if filename == "untrusted" else "ca"
        extensions = "extendedKeyUsage=clientAuth\n"
        if filename == "server":
            extensions = "extendedKeyUsage=serverAuth\nsubjectAltName=DNS:tower-broker\n"
        (directory / "extensions.cnf").write_text(extensions, encoding="ascii")
        command("req", "-new", "-newkey", "rsa:2048", "-nodes", "-subj", f"/CN={cn}",
                "-keyout", f"{filename}.key", "-out", f"{filename}.csr")
        command("x509", "-req", "-in", f"{filename}.csr", "-CA", f"{ca}.crt",
                "-CAkey", f"{ca}.key", "-set_serial", str(serial), "-days", "2",
                "-out", f"{filename}.crt", "-extfile", "extensions.cnf")


class BrokerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory(prefix="tower-ta03-")
        cls.addClassCleanup(temporary.cleanup)
        cls.directory = Path(temporary.name)
        make_certs(cls.directory)
        # Mount only the broker's own material at the server boundary.
        server = cls.directory / "broker"
        server.mkdir()
        for filename in ("ca.crt", "server.crt", "server.key"):
            shutil.copyfile(cls.directory / filename, server / filename)
            (server / filename).chmod(0o644)
        cls.project = "tower-ta03-" + uuid4().hex
        cls.container = cls.project + "-broker"
        cls.network = cls.project + "_default"
        cls.env = {**os.environ, "TOWER_BROKER_CERT_DIR": str(server)}
        cls.compose = ("docker", "compose", "-p", cls.project, "-f", str(BROKER / "compose.yaml"),
                       "-f", str(BROKER / "tests" / "compose.ta03.yaml"))
        cls.addClassCleanup(run, *cls.compose, "down", "--volumes", "--remove-orphans", env=cls.env)
        run(*cls.compose, "run", "--no-deps", "--use-aliases", "--detach", "--name", cls.container,
            "rabbitmq", env=cls.env)
        cls.wait_for_broker()
        users = json.loads(run("docker", "exec", cls.container, "rabbitmqctl", "list_users", "--formatter", "json"))
        if users:
            raise AssertionError("Broker descartável iniciou com usuários padrão")
        fixture = cls.directory / "definitions.json"
        fixture.write_text(json.dumps(definitions("ta03", ["phone_a", "phone_b"])), encoding="utf-8")
        run("docker", "cp", str(fixture), f"{cls.container}:/tmp/ta03.json")
        run("docker", "exec", cls.container, "rabbitmqctl", "import_definitions", "/tmp/ta03.json")
        fixture.write_text(json.dumps(definitions("other", ["phone_b"])), encoding="utf-8")
        run("docker", "cp", str(fixture), f"{cls.container}:/tmp/ta03.json")
        run("docker", "exec", cls.container, "rabbitmqctl", "import_definitions", "/tmp/ta03.json")

    @classmethod
    def wait_for_broker(cls):
        for _ in range(60):
            status = run("docker", "inspect", "--format", "{{.State.Status}} {{.State.Health.Status}}", cls.container)
            if status == "running healthy":
                return
            if status.startswith("exited"):
                break
            time.sleep(1)
        raise RuntimeError(run("docker", "logs", cls.container))

    def client(self, case, *options):
        client = self.directory / "client"
        client.mkdir(exist_ok=True)
        for filename in ("ca.crt", "phone_a.crt", "phone_a.key", "phone_b.crt", "phone_b.key",
                         "svc-validator.crt", "svc-validator.key", "svc-orchestrator.crt",
                         "svc-orchestrator.key", "unregistered.crt", "unregistered.key",
                         "untrusted.crt", "untrusted.key"):
            shutil.copyfile(self.directory / filename, client / filename)
        return run(
            "docker", "run", "--pull=never", "--network", self.network, *options,
            "--mount", f"type=bind,source={client},target=/certs,readonly",
            "--mount", f"type=bind,source={PROCESSING},target=/processing,readonly",
            "--mount", f"type=bind,source={BROKER / 'tests'},target=/tests,readonly",
            "--mount", f"type=bind,source={WHEELS},target=/wheels,readonly",
            "-e", "PYTHONPATH=/processing", "python:3.14-slim", "sh", "-ec",
            "python -m pip install --quiet --no-index --no-deps /wheels/pika-1.5.0-py3-none-any.whl; "
            'exec python -B /tests/client_cases.py "$1"', "ta03", case,
        )

    def test_amqps_access_and_redelivery_after_broker_restart(self):
        self.assertEqual(run("docker", "network", "inspect", "--format", "{{.Internal}}", self.network), "true")
        self.assertIn("ACL e TLS validados", self.client("access", "--rm"))
        consumer = self.project + "-consumer"
        self.client("hold", "--detach", "--name", consumer)
        self.addCleanup(run, "docker", "rm", "--force", consumer)
        for _ in range(30):
            if "UNACKED" in run("docker", "logs", consumer):
                break
            time.sleep(1)
        else:
            self.fail(run("docker", "logs", consumer))
        run("docker", "restart", self.container)
        self.wait_for_broker()
        self.assertIn("Reentrega confirmada", self.client("recover", "--rm"))
