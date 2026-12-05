from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import json
import unittest
from unittest.mock import patch

import numpy as np
from pypdf import PdfReader

from tower_control.multichannel import RATE
from tower_minutes.pdf import render_pdf
from tower_minutes.model import build_document
from tower_multichannel.pipeline import Settings, _speech_tracks, process
from tower_multichannel.reconstruct import Channel, drift_from_audio, reconstruct, regions
from tower_multichannel.storage import apply_transcript
from tower_multichannel.transcribe import Activity, consolidate, transcribe


ORIGIN = datetime(2026, 12, 1, tzinfo=timezone.utc)


def chunk(device, seq, start, samples=6 * RATE, *, final=False, duration=None, value=1000):
    at = ORIGIN + timedelta(seconds=start)
    end = at + timedelta(seconds=samples / RATE if duration is None else duration)
    return {"device_id": device, "period": 1, "stream_id": device, "seq": seq, "samples": samples,
            "is_last": final, "captured_at": at, "capture_end": end,
            "received_at": end + timedelta(seconds=1), "pcm": np.full(samples, value, dtype="<i2").tobytes()}


class MultichannelTests(unittest.TestCase):
    def test_reorders_frames_resamples_drift_and_keeps_valid_channel_after_disconnect(self):
        rows = [chunk("a", 1, 6.006, duration=6.006, value=2000),
                chunk("b", 2, 12.02, RATE, final=True), chunk("b", 0, .02),
                chunk("a", 0, 0, duration=6.006),
                chunk("a", 2, 12.012, RATE, final=True, duration=1.001)]
        with TemporaryDirectory() as name:
            channels, _, warnings, delays = reconstruct(
                ORIGIN, {1: (ORIGIN, ORIGIN + timedelta(seconds=14))}, rows, lambda r: r["pcm"],
                Path(name), max_channels=5,
            )
            self.assertEqual([c.device for c in channels], ["a", "b"])
            self.assertEqual(list(channels[0].pcm[96095:96097]), [1000, 2000])
            self.assertEqual(channels[1].pcm[RATE * 7], 0)
            self.assertTrue(any(devices == (0,) for _, _, devices in regions(channels)))
            self.assertEqual(warnings[0]["code"], "MISSING_CHUNKS")
            self.assertEqual(warnings[0]["first_seq"], 1)
            self.assertTrue(all(delay == 1000 for delay in delays))
            del channels

    def test_acoustic_drift_preserves_constant_arrival_delay(self):
        rng = np.random.default_rng(42)
        reference = rng.integers(-3000, 3000, 62 * RATE, dtype=np.int16)
        target = np.roll(reference, 12)
        self.assertEqual(drift_from_audio(reference, target, 0, len(reference)), 0.)
        for seconds in (20, 40, 60):
            amount = 12 + seconds // 2
            start = RATE * seconds
            target[start:start + 2 * RATE] = reference[start - amount:start + 2 * RATE - amount]
        self.assertAlmostEqual(drift_from_audio(reference, target, 0, len(reference)), -0.5 / RATE, places=7)

    def test_windows_reconcile_boundary_and_keep_context(self):
        class Decoder:
            prompts = []

            def timed_words(self, _audio, *, prompt):
                self.prompts.append(prompt)
                return ([(20 * RATE, 20 * RATE + 400, " Vamos", .9),
                         (21 * RATE, 21 * RATE + 400, " revisar", .8)] if not prompt else
                        [(2 * RATE, 2 * RATE + 400, " Vamos", .9),
                         (3 * RATE, 3 * RATE + 400, " revisar", .8),
                         (4 * RATE, 4 * RATE + 400, " hoje.", .95)])

        decoder = Decoder()
        words = transcribe(decoder.timed_words, np.zeros(26 * RATE, dtype="<i2"), 0, 24 * RATE, 6 * RATE)
        self.assertEqual([row[2].strip() for row in words], ["Vamos", "revisar", "hoje."])
        self.assertEqual(decoder.prompts, ["", "Vamos"])

    def test_mono_fallback_keeps_overlap_marker_and_does_not_repeat_same_pcm(self):
        pcm = np.ones(12 * RATE, dtype="<i2")
        channels = [Channel("sensor", pcm, ((0, len(pcm)),), 1.)]
        activities = [Activity("SPEAKER_00", 0, 7 * RATE), Activity("SPEAKER_01", 5 * RATE, 9 * RATE)]
        pieces, unresolved, warnings = _speech_tracks(
            Path("."), [], [], channels, list(regions(channels)), activities,
        )
        self.assertEqual([(a, b) for a, b, _ in pieces["SPEAKER_01"]], [(7 * RATE, 9 * RATE)])
        self.assertEqual(unresolved, [Activity("SPEAKER_01", 5 * RATE, 7 * RATE)])
        self.assertTrue(warnings[0]["possible_overlap_loss"])
        self.assertEqual(warnings[0]["reasons"], ["SINGLE_MICROPHONE"])

    def test_mono_fallback_reports_missing_simultaneous_capture_without_claiming_overlap(self):
        pcm = np.ones(4 * RATE, dtype="<i2")
        channels = [Channel("a", pcm, ((0, 2 * RATE),), 1.),
                    Channel("b", pcm, ((2 * RATE, 4 * RATE),), 1.)]
        activities = [Activity("SPEAKER_00", 0, 2 * RATE), Activity("SPEAKER_01", 2 * RATE, 4 * RATE)]
        _, unresolved, warnings = _speech_tracks(Path("."), [], [], channels, list(regions(channels)), activities)
        self.assertEqual(unresolved, [])
        self.assertEqual(warnings, [{"code": "MONO_FALLBACK", "reasons": ["NO_SIMULTANEOUS_AUDIO"],
                                     "possible_overlap_loss": False}])

    def test_mono_fallback_reports_missing_gss_output_when_two_microphones_captured(self):
        pcm = np.ones(4 * RATE, dtype="<i2")
        channels = [Channel(device, pcm, ((0, 4 * RATE),), 1.) for device in ("a", "b")]
        activities = [Activity("SPEAKER_00", 0, 4 * RATE)]
        _, _, warnings = _speech_tracks(Path("."), [], [], channels, list(regions(channels)), activities)
        self.assertEqual(warnings[0]["reasons"], ["GSS_COVERAGE"])

    def test_pdf_uses_the_same_beta_notice_for_complete_and_incomplete_records(self):
        notice = "Versão beta O registro pode estar incompleto, com intervalos sem áudio ou trechos inaudíveis."
        snapshot = {"room_id": "room", "version": 1, "segments": [],
                    "metadata": {"title": "Reunião", "started_at": ORIGIN.isoformat(),
                                 "ended_at": ORIGIN.isoformat(), "participants": [],
                                 "net_audio_ms": 12000}}
        with TemporaryDirectory() as name:
            path = Path(name) / "ata.pdf"
            for multichannel in (False, True):
                for complete in (True, False):
                    with self.subTest(multichannel=multichannel, complete=complete):
                        snapshot["complete"] = complete
                        snapshot["metadata"].update(
                            multichannel=multichannel,
                            losses=[] if complete else [{"turn": 1, "cause": "UNKNOWN_TAIL"}],
                            acoustic_warnings=[] if complete else [
                                {"code": "NO_CHANNEL"},
                                {"code": "MONO_FALLBACK", "reasons": ["SINGLE_MICROPHONE"]},
                            ],
                        )
                        doc = build_document([], None, multichannel=multichannel)
                        doc["unverified_items"] = int(not complete)
                        render_pdf(path, snapshot, doc)
                        with PdfReader(path) as pdf:
                            text = " ".join(pdf.pages[0].extract_text().split())
                        self.assertEqual(text.count(notice), 1)
                        for old in ("Registro completo", "Registro incompleto", "A síntese omitiu",
                                    "Lacunas registradas", "Trechos processados em canal único",
                                    "Há intervalos sem áudio de nenhum microfone"):
                            self.assertNotIn(old, text)

    def test_fallback_does_not_assign_an_isolated_speaker_again_to_another_speaker(self):
        pcm = np.ones(4 * RATE, dtype="<i2")
        channel = Channel("sensor", pcm, ((0, len(pcm)),), 1.)
        first = Activity("SPEAKER_00", 0, 4 * RATE)
        second = Activity("SPEAKER_01", RATE, 3 * RATE)
        with TemporaryDirectory() as name:
            directory = Path(name)
            np.save(directory / "first.npy", pcm)
            pieces, lost, warnings = _speech_tracks(
                directory, [("region", first.speaker, 0, "first.npy")], [{"id": "region", "start": 0}],
                [channel], list(regions([channel])), [first, second],
            )
        self.assertEqual(pieces[second.speaker], [])
        self.assertEqual(lost, [second])
        self.assertTrue(warnings[0]["possible_overlap_loss"])

    def test_pipeline_separates_tracks_and_persists_speaker_timestamps_for_pdf(self):
        rows = [chunk("a", 0, 0), chunk("a", 1, 6, final=True),
                chunk("b", 0, 0, value=3000), chunk("b", 1, 6, final=True, value=3000)]

        def stage(name, directory, _timeout):
            if name == "diarize":
                (directory / "diarization.json").write_text('[["A", 1, 8], ["B", 5, 7]]')
            else:
                np.save(directory / "a.npy", np.full(7 * RATE, 1000, dtype="<i2"))
                np.save(directory / "b.npy", np.full(2 * RATE, 3000, dtype="<i2"))
                (directory / "enhanced.json").write_text(
                    '[["region00000", "SPEAKER_00", 16000, "a.npy"],'
                    '["region00000", "SPEAKER_01", 80000, "b.npy"]]'
                )
                rttm = (directory / "region00000/activity.rttm").read_text()
                self.assertIn("SPEAKER_00", rttm)
                self.assertIn("SPEAKER_01", rttm)

        def decode(pcm, **_):
            text = " Vamos revisar." if pcm[:2] == b"\xe8\x03" else " Mas precisamos decidir."
            return [(5 * RATE, 5 * RATE + 600, text, .99)] if text.startswith(" Vamos") else [(0, 600, text, .98)]

        model = SimpleNamespace(timed_words=decode)
        with (patch("tower_multichannel.pipeline.run_stage", side_effect=stage),
              patch("tower_multichannel.pipeline.LocalWhisper", return_value=model) as whisper,
              patch("tower_multichannel.pipeline._transcribe_on_gpu", side_effect=OSError) as gpu,
              patch.dict("os.environ", {"TOWER_STT_MODEL_PATH": "checkpoint", "TOWER_STT_DEVICE": "cuda",
                                        "TOWER_DISABLE_GSS": "0"}),
              self.assertLogs("tower_multichannel.pipeline", level="WARNING")):
            result = process(ORIGIN, {1: (ORIGIN, ORIGIN + timedelta(seconds=12))}, rows, lambda r: r["pcm"],
                             settings=Settings())
        gpu.assert_called_once()
        whisper.assert_called_once_with("checkpoint", "cpu")
        self.assertEqual(result["speakers"], 2)
        self.assertEqual(result["warnings"], [])
        self.assertEqual([x["start_ms"] for x in result["segments"]], [5000, 6000])
        self.assertTrue(all(item["overlapping"] for item in result["segments"]))

        snapshot = {"room_id": "room", "version": 1, "metadata": {"title": "Reunião",
                    "started_at": ORIGIN.isoformat(), "ended_at": (ORIGIN + timedelta(seconds=12)).isoformat(),
                    "participants": [], "losses": [], "net_audio_ms": 12000, "multichannel": True}}
        apply_transcript(snapshot, result)
        doc = build_document(snapshot["segments"], lambda _: {
            "summary": [], "topics": [], "decisions": [], "action_items": [],
            "proposals": [{"evidence": "E0002", "quote": "Vamos revisar."}],
            "pending": [{"evidence": "E0002", "quote": "prazo inventado"}], "conclusions": [],
        }, multichannel=True)
        self.assertEqual(doc["proposals"][0]["quote"], "Vamos revisar.")
        self.assertEqual(doc["pending"], [])
        with TemporaryDirectory() as name:
            path = Path(name) / "ata.pdf"
            render_pdf(path, snapshot, doc)
            pdf = PdfReader(path)
            text = " ".join(page.extract_text() for page in pdf.pages)
            self.assertIn("SPEAKER_00", text)
            self.assertIn("fala sobreposta", text)
            self.assertIn("Propostas", text)
            self.assertNotIn("prazo inventado", text)

    def test_long_capture_keeps_offsets_and_accepts_configurable_block_size(self):
        rows = [chunk("a", index, index * 2, 2 * RATE, final=(index == 149))
                | {"block_samples": 2 * RATE} for index in range(150)]
        with TemporaryDirectory() as name:
            channels, duration, warnings, _ = reconstruct(
                ORIGIN, {1: (ORIGIN, ORIGIN + timedelta(minutes=5))}, rows[::-1], lambda row: row["pcm"],
                Path(name), max_channels=5,
            )
            self.assertEqual(duration, 300 * RATE)
            self.assertEqual(channels[0].coverage, ((0, duration),))
            self.assertEqual(warnings, [])
            self.assertEqual(channels[0].pcm[-1], 1000)
            del channels

    def test_consolidation_marks_low_confidence_and_includes_other_speakers(self):
        rows = consolidate({"SPEAKER_00": [(0, RATE, " palavra", np.float32(.2))]},
                           [Activity("SPEAKER_01", 0, RATE // 2)],
                           [Activity("SPEAKER_01", 0, RATE // 2)], threshold=.5)
        self.assertEqual(rows[0]["text"], "[inaudível]")
        self.assertTrue(rows[1]["overlapping"])
        self.assertTrue(rows[1]["low_confidence"])
        json.dumps(rows)
