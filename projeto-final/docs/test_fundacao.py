"""Testes de TA01 com simuladores vinculados aos endereços de loopback."""

import json
from pathlib import Path
import runpy
import ssl
import tempfile
import threading
import unittest

import verificar_fundacao as foundation


class TestConfiguration(unittest.TestCase):
    def test_example_matches_contracts(self):
        endpoints = foundation.read_environment(foundation.EXAMPLE)
        self.assertNotEqual(endpoints["broker"][0], endpoints["processamento"][0])

    def test_rejects_shared_hosts_and_mismatched_contract_version(self):
        for key, value, expected in (
            ("broker", {"amqps": "amqps://processamento.example.test:5671"}, "endereços distintos"),
            ("contratos", {"versao": "0.0.0", "envelope_amqp": 2}, "diverge dos rascunhos"),
        ):
            with self.subTest(key=key):
                data = foundation.read_json(foundation.EXAMPLE)
                data[key] = value
                with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", suffix=".json", delete=False) as file:
                    json.dump(data, file)
                path = Path(file.name)
                self.addCleanup(path.unlink)
                with self.assertRaisesRegex(ValueError, expected):
                    foundation.read_environment(path)


class TestLocalProbe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        repo = foundation.DOCS.parents[1]
        issue = runpy.run_path(str(repo / "marco-4" / "servidor" / "pki.py"))["issue"]

        temp_root = Path(tempfile.gettempdir()).resolve()
        directory = tempfile.TemporaryDirectory(prefix="tower-tf01-", dir=temp_root)
        folder = Path(directory.name).resolve()
        if folder.parent != temp_root:
            raise ValueError("O diretório da fixture precisa estar dentro do temporário do sistema.")
        cls.addClassCleanup(directory.cleanup)

        cls.endpoints = {}
        trust = []
        for role, host in (("processamento", "127.0.0.1"), ("broker", "127.0.0.2")):
            entry = folder / role
            ca = issue(entry, [host])
            trust.append(ca.read_bytes())
            server = foundation.test_server(role, (host, 0), entry / "server.pem", entry / "server-key.pem")
            cls.endpoints[role] = server.server_address
            worker = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
            worker.start()
            cls.addClassCleanup(server.server_close)
            cls.addClassCleanup(worker.join, 5)
            cls.addClassCleanup(server.shutdown)
            if role == "processamento":
                cls.processing_ca = ca
        cls.both_ca = folder / "ca-ensaio.pem"
        cls.both_ca.write_bytes(b"".join(trust))

    def test_finds_both_services(self):
        foundation.probe(self.endpoints, self.both_ca)

    def test_rejects_untrusted_broker(self):
        with self.assertRaises(ssl.SSLCertVerificationError):
            foundation.probe(self.endpoints, self.processing_ca)
