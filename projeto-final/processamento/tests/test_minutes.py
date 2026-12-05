from contextlib import contextmanager
from io import BytesIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tower_minutes.model import EvidenceError, LocalMinutes, ModelError, build_document, validate
from tower_minutes.pdf import render_pdf
from tower_minutes.runtime import ManagedMinutes
from tower_minutes.storage import artifact_path


class MinutesEvidenceTests(unittest.TestCase):
    def test_verifies_citations_and_does_not_infer_owner_from_a_substring(self):
        references = [{"evidence": "E0001", "text": "Mariana revisará o manual até sexta-feira."}]
        source = {"evidence": "E0001", "quote": "Mariana revisará o manual até sexta-feira."}
        sections = {"summary": [source], "topics": [], "decisions": [], "action_items": []}
        self.assertEqual(validate(sections, references), sections)
        for owner, due in [("Ana", "sexta-feira"), ("Mariana", "quarta-feira")]:
            with self.subTest(owner=owner, due=due), self.assertRaises(EvidenceError):
                validate({**sections, "action_items": [{**source, "owner": owner, "due": due}]}, references)
        with self.assertRaises(EvidenceError):
            validate({**sections, "decisions": [{**source, "quote": "Comprar outro manual."}]}, references)

    def test_joins_contiguous_finals_for_grounded_action_and_skips_model_for_empty_meeting(self):
        segments = [
            {"evidence": "E0001", "turn": 1, "start_ms": 0, "end_ms": 1100, "text": "Ana revisará o manual"},
            {"evidence": "E0002", "turn": 1, "start_ms": 1250, "end_ms": 1900, "text": "até sexta-feira."},
        ]
        action = {"evidence": "E0001-E0002", "quote": "Ana revisará o manual até sexta-feira.",
                  "owner": "Ana", "due": "sexta-feira"}
        empty = {"summary": [], "topics": [], "decisions": [], "action_items": []}

        def model(items):
            self.assertEqual(items, [{"evidence": action["evidence"], "text": action["quote"]}])
            return {**empty, "action_items": [action]}

        self.assertEqual(build_document(segments, model)["action_items"], [action])
        self.assertEqual(build_document([], model), empty)

    def test_artifact_paths_are_resolved_inside_the_processing_directory(self):
        root = Path.cwd() / "atas"
        self.assertEqual(artifact_path(root, "snapshot/v1-job.pdf"), root / "snapshot" / "v1-job.pdf")
        for value in ("../externa.pdf", "snapshot/ata.json", str(Path.cwd() / "ata.pdf")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                artifact_path(root, value)

    def test_invalid_citation_preserves_verified_items_and_summary(self):
        transcript = "Ana revisará o manual até sexta-feira."
        segments = [{"evidence": "E0001", "turn": 1, "start_ms": 0, "end_ms": 1200, "text": transcript}]
        valid = {"evidence": "E0001", "quote": transcript, "owner": "Ana", "due": "sexta-feira"}
        malformed = {"evidence": "E9999", "quote": "Comprar outro manual."}
        document = build_document(segments, lambda _: {
            "summary": [malformed], "topics": [], "decisions": [malformed], "action_items": [valid]})
        self.assertEqual(document["action_items"], [valid])
        self.assertEqual(document["decisions"], [])
        self.assertEqual(document["summary"], [{"evidence": "E0001", "quote": transcript}])
        self.assertEqual(document["unverified_items"], 2)

    def test_invalid_model_structure_still_yields_a_literal_summary(self):
        segments = [{"evidence": "E0001", "turn": 1, "start_ms": 0, "end_ms": 1200,
                     "text": "A revisão do manual foi discutida."}]
        document = build_document(segments, lambda _: {"summary": "Resumo inválido"})
        self.assertEqual(document["summary"], [{"evidence": "E0001", "quote": segments[0]["text"]}])
        self.assertEqual(document["unverified_items"], 1)
        self.assertEqual(document["decisions"], [])

    def test_minutes_allow_slow_multichannel_generation_on_cpu(self):
        segments = [{"evidence": "E0001", "turn": 1, "start_ms": 0, "end_ms": 1200,
                     "text": "A revisão do manual foi discutida."}]
        citation = {"evidence": "E0001", "quote": segments[0]["text"]}
        model = LocalMinutes("http://127.0.0.1:8080")

        def generate(req, *, timeout):
            query = json.loads(req.data)
            # A CPU do ensaio gerava cerca de cinco tokens por segundo.
            elapsed = 30 + query["max_tokens"] / 4.9
            if elapsed > timeout:
                raise TimeoutError("A síntese ainda estava em andamento")
            sections = query["response_format"]["json_schema"]["schema"]["properties"]
            document = {**dict.fromkeys(sections, []), "topics": [citation]}
            response = {"choices": [{"message": {"content": json.dumps(document)}}]}
            return BytesIO(json.dumps(response).encode())

        with patch.object(model.http, "open", side_effect=generate):
            document = build_document(segments, lambda batch: model(batch, multichannel=True), multichannel=True)
        self.assertEqual(document["topics"], [citation])

    @unittest.skipUnless(os.environ.get("TOWER_MINUTES_TEST_URL"), "TA12 facultativo com Qwen local")
    def test_qwen_locally_builds_a_grounded_minutes_pdf(self):
        from pypdf import PdfReader

        snapshot = {
            "room_id": "pauta-ta12", "version": 1, "complete": True,
            "metadata": {"title": "Revisão do manual", "started_at": "2026-11-30T15:00:00+00:00",
                         "ended_at": "2026-11-30T15:02:00+00:00", "net_audio_ms": 7500,
                         "coordinator": "Ana Costa", "participants": ["Ana Costa", "Bruno Lima"], "losses": []},
            "segments": [
                {"evidence": "E0001", "turn": 1, "start_ms": 0, "end_ms": 2200, "speaker": "Ana Costa",
                 "text": "Decidimos publicar o manual revisado."},
                {"evidence": "E0002", "turn": 1, "start_ms": 2250, "end_ms": 4500, "speaker": "Ana Costa",
                 "text": "Ana Costa vai revisar o manual até sexta-feira."},
            ],
        }
        document = build_document(snapshot["segments"], LocalMinutes(os.environ["TOWER_MINUTES_TEST_URL"]))
        self.assertTrue(document["summary"] and document["topics"], document)
        self.assertTrue(document["decisions"], document)
        self.assertTrue(any(item["owner"] == "Ana Costa" and item["due"] == "sexta-feira"
                            for item in document["action_items"]), document)
        with TemporaryDirectory() as temp:
            output = os.environ.get("TOWER_MINUTES_SAMPLE_DIR")
            pdf = (Path(output).resolve() if output else Path(temp)) / "ta12-ata-qwen.pdf"
            render_pdf(pdf, snapshot, document)
            text = " ".join(page.extract_text() for page in PdfReader(pdf).pages)
            self.assertIn("Ana Costa", text)
            self.assertIn("E0001-E0002", text)


class ManagedMinutesTests(unittest.TestCase):
    def test_keeps_one_server_per_document_and_releases_gpu_before_cpu_retry(self):
        segments = [{"evidence": f"E{index:04}", "turn": index, "start_ms": index * 1000,
                     "end_ms": index * 1000 + 500, "text": f"Item {index}. " * 70} for index in range(9)]
        events = []
        gpu_batches = 0

        @contextmanager
        def server(_checkpoint, binary, *, gpu):
            events.append(("start", binary))
            try:
                yield binary, None
            finally:
                events.append(("stop", binary))

        def model(binary):
            def complete(batch, *, multichannel):
                nonlocal gpu_batches
                events.append(("batch", binary))
                if binary == "gpu":
                    gpu_batches += 1
                    if gpu_batches == 2:
                        raise ModelError("GPU indisponível durante o segundo lote")
                return {"summary": [], "topics": [], "decisions": [], "action_items": []}
            return complete

        managed = ManagedMinutes("checkpoint", "cpu", "gpu")
        with (patch("tower_minutes.runtime.model_server", side_effect=server),
              patch("tower_minutes.runtime.LocalMinutes", side_effect=model),
              self.assertLogs("tower_minutes.runtime", level="WARNING")):
            for _ in range(2):
                self.assertTrue(managed.build(segments, [], multichannel=True)["summary"])
            self.assertEqual(managed.build([], [], multichannel=False)["summary"], [])
        self.assertEqual(events, [
            ("start", "gpu"), ("batch", "gpu"), ("batch", "gpu"), ("stop", "gpu"),
            ("start", "cpu"), ("batch", "cpu"), ("batch", "cpu"), ("stop", "cpu"),
            ("start", "gpu"), ("batch", "gpu"), ("batch", "gpu"), ("stop", "gpu"),
        ])
