import argparse
from contextlib import redirect_stdout
from hashlib import sha256
import importlib.util
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


spec = importlib.util.spec_from_file_location("ensaiar", Path(__file__).resolve().parents[2] / "ensaiar.py")
ensaiar = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ensaiar)


class AcceptanceRunnerTests(unittest.TestCase):
    def test_sala_rejects_loopback(self):
        with self.assertRaises(argparse.ArgumentTypeError):
            ensaiar.endpoint("127.0.0.1:5671")
        self.assertEqual(ensaiar.endpoint("192.168.1.10:5671"), ("192.168.1.10", 5671))

    def test_sala_rejects_reverse_of_service_port(self):
        responses = ["List of devices attached\nphone device", "0", "UsbFfs tcp:5671 tcp:5671"]
        with patch.object(ensaiar, "adb", side_effect=responses):
            with self.assertRaisesRegex(ValueError, "ADB reverse"):
                ensaiar.inspect_devices("adb", ["phone"], {"tcp:5671"})

    def test_wrong_pdf_hash_leaves_ac07_pending(self):
        with TemporaryDirectory() as temp:
            directory = Path(temp)
            pdf = directory / "ata.pdf"
            pdf.write_bytes(b"%PDF-1.4\nfixture")
            report = {"casos": {}}
            with patch("builtins.input", side_effect=["a", "Dreno observado", str(pdf), "0" * 64]):
                with redirect_stdout(io.StringIO()):
                    code = ensaiar.guide({"AC07": "Dreno"}, None, directory, report)
            self.assertEqual(code, 2)
            persisted = json.loads((directory / "relatorio.json").read_text(encoding="utf-8"))
            self.assertEqual(persisted["casos"]["AC07"]["estado"], "pendente")
            self.assertIn("diverge", persisted["casos"]["AC07"]["erro"])

    def test_ac08_requires_original_from_ac07(self):
        with TemporaryDirectory() as temp:
            pdf = Path(temp) / "ata.pdf"
            contents = b"%PDF-1.4\nfixture"
            pdf.write_bytes(contents)
            digest = sha256(contents).hexdigest()
            report = {"casos": {"AC07": {"pdf": {"sha256": digest}}}}
            with patch("builtins.input", side_effect=[str(pdf), digest]):
                self.assertEqual(ensaiar.record_pdf("AC08", report)["sha256"], digest)
            report["casos"]["AC07"]["pdf"]["sha256"] = "0" * 64
            with patch("builtins.input", side_effect=[str(pdf), digest]):
                with self.assertRaisesRegex(ValueError, "AC07"):
                    ensaiar.record_pdf("AC08", report)

    def test_metrics_keep_failure_distribution_separate(self):
        with TemporaryDirectory() as temp:
            csv_path = Path(temp) / "metricas.csv"
            csv_path.write_text(
                "condicao,metrica,valor_ms\n"
                "lan_saudavel,primeira_parcial,2410\n"
                "lan_saudavel,parcial_continua,3010\n"
                "lan_saudavel,handoff,1850\n"
                "lan_saudavel,broker,90\n"
                "queda_wifi,handoff,4000\n",
                encoding="utf-8",
            )
            with patch("builtins.input", return_value=str(csv_path)):
                measured = ensaiar.record_metrics()
            self.assertTrue(measured["metas"]["handoff"]["atingida"])
            self.assertFalse(measured["metas"]["parcial_continua"]["atingida"])
            self.assertEqual(measured["distribuicoes"]["queda_wifi"]["handoff"]["p95"], 4000)

    def test_sala_stops_without_initial_wan_confirmation(self):
        with TemporaryDirectory() as temp:
            directory = Path(temp)
            apk = directory / "teste.apk"
            apk.write_bytes(b"apk")
            args = argparse.Namespace(adb="adb", serial=["a", "b", "c", "d"], apk=apk, modelo=[],
                                      ingresso=("192.168.1.10", 8443), broker=("192.168.1.11", 5671),
                                      fase="tf15")
            report = {}
            with (patch.object(ensaiar, "inspect_devices", return_value=[]),
                  patch.object(ensaiar, "probe_services") as probe,
                  patch("builtins.input", return_value="")):
                with self.assertRaisesRegex(ValueError, "confirmação inicial"):
                    ensaiar.run_room(args, directory, report)
            probe.assert_not_called()
            self.assertEqual(report["casos"], {})

    def test_ac11_requires_final_wan_confirmation(self):
        with TemporaryDirectory() as temp:
            report = {"casos": {}}
            with (patch.object(ensaiar, "probe_services"),
                  patch("builtins.input", side_effect=["a", "Fluxo observado", ""]),
                  redirect_stdout(io.StringIO())):
                code = ensaiar.guide({"AC11": "Offline"}, None, Path(temp), report)
            self.assertEqual(code, 2)
            self.assertEqual(report["casos"]["AC11"]["estado"], "pendente")
