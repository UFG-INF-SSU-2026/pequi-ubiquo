from collections import defaultdict
from contextlib import ExitStack
from dataclasses import asdict, dataclass
from functools import partial
import json
import logging
import os
from pathlib import Path
import subprocess
import sys
import sysconfig
from tempfile import TemporaryDirectory
from time import perf_counter
import wave

import numpy as np

from tower_control.multichannel import RATE
from tower_stt.model import LocalWhisper

from .reconstruct import drift_from_audio, intervals, reconstruct, regions, sample, span
from .transcribe import Activity, consolidate, transcribe


LOG = logging.getLogger(__name__)


class PipelineError(RuntimeError):
    pass


@dataclass(frozen=True)
class Settings:
    max_channels: int = 5
    window: int = 24 * RATE
    overlap: int = 6 * RATE
    language: str = "pt"
    confidence: float = .5
    timeout: int = 7200

    @classmethod
    def from_env(cls):
        config = cls(int(os.environ.get("TOWER_MAX_CHANNELS", "5")),
                     sample(float(os.environ.get("TOWER_TRANSCRIPT_WINDOW", "24"))),
                     sample(float(os.environ.get("TOWER_TRANSCRIPT_OVERLAP", "6"))),
                     os.environ.get("TOWER_TRANSCRIPT_LANGUAGE", "pt"),
                     float(os.environ.get("TOWER_TRANSCRIPT_CONFIDENCE", ".5")),
                     int(os.environ.get("TOWER_ACOUSTIC_TIMEOUT", "7200")))
        if (not 1 <= config.max_channels <= 32 or not 0 <= config.overlap < config.window <= 30 * RATE
                or not 0 <= config.confidence <= 1 or config.timeout < 1):
            raise ValueError("Configuração multicanal inválida")
        return config


def write_wav(path, pcm, start, end, *, drifts=()):
    with wave.open(str(path), "wb") as output:
        output.setparams((len(pcm), 2, RATE, end - start, "NONE", "not compressed"))
        for left in range(start, end, 6 * RATE):
            right = min(end, left + 6 * RATE)
            block = np.column_stack([channel[left:right] for channel in pcm]).astype("<i2", copy=False)
            for index, slope in enumerate(drifts):
                if slope:
                    positions = np.arange(left, right)
                    source = positions - (positions - start) * slope
                    a = max(start, int(np.floor(source.min())))
                    b = min(end, int(np.ceil(source.max())) + 1)
                    block[:, index] = np.interp(source, np.arange(a, b), pcm[index][a:b])
            output.writeframesraw(block.tobytes())


def run_stage(stage, directory, timeout):
    option = "TOWER_PYANNOTE_PYTHON" if stage == "diarize" else "TOWER_GSS_PYTHON"
    python = os.environ.get(option, sys.executable)
    env = {**os.environ, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
           "PYANNOTE_METRICS_ENABLED": "0"}
    script = Path(__file__).with_name("runtime.py").resolve()
    try:
        subprocess.run([python, str(script), stage, str(directory)], env=env, check=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as exc:
        raise PipelineError(f"Falha na etapa {stage}") from exc


def global_activities(directory, timeout, duration):
    run_stage("diarize", directory, timeout)
    raw = json.loads((directory / "diarization.json").read_text(encoding="utf-8"))
    labels = {}
    activity = defaultdict(list)
    for label, start, end in sorted(raw, key=lambda row: (row[1], row[2], row[0])):
        left, right = max(0, sample(start)), min(duration, sample(end))
        if left < right:
            speaker = labels.setdefault(label, f"SPEAKER_{len(labels):02d}")
            activity[speaker].append((left, right))
    return sorted((Activity(speaker, start, end) for speaker, spans in activity.items()
                   for start, end in intervals(spans)), key=lambda part: (part.start, part.end, part.speaker))


def regional_jobs(directory, channels, availability, activities):
    jobs = []
    for index, (start, end, available) in enumerate(availability):
        if len(available) < 2:
            continue
        parts = [Activity(part.speaker, max(start, part.start), min(end, part.end))
                 for part in activities if part.end > start and part.start < end]
        if not parts:
            continue
        identity = f"region{index:05d}"
        folder = directory / identity
        folder.mkdir()
        signals = [channels[channel].pcm for channel in available]
        drifts = [0., *(drift_from_audio(signals[0], signal, start, end) for signal in signals[1:])]
        write_wav(folder / "input.wav", signals, start, end, drifts=drifts)
        records = [f"SPEAKER {identity} 1 {(part.start - start) / RATE:.7f} "
                   f"{(part.end - part.start) / RATE:.7f} <NA> <NA> {part.speaker} <NA> <NA>"
                   for part in parts]
        (folder / "activity.rttm").write_text("\n".join(records) + "\n", encoding="utf-8")
        jobs.append({"id": identity, "start": start, "end": end, "drift_ppm": [round(n * 1e6, 2) for n in drifts]})
    return jobs


def _uncovered(start, end, spans):
    for left, right in intervals(spans):
        if right <= start or left >= end:
            continue
        if start < left:
            yield start, left
        start = max(start, right)
    if start < end:
        yield start, end


def _speech_tracks(directory, enhanced, jobs, channels, availability, activities):
    pieces = defaultdict(list)
    lost = []
    warnings = []
    offsets = {job["id"]: job["start"] for job in jobs}
    for identity, speaker, position, filename in enhanced:
        signal = np.load(directory / filename, allow_pickle=False)
        start = offsets[identity] + position
        pieces[speaker].append((start, start + len(signal), signal))
    separated = {speaker: intervals((start, end) for start, end, _ in spans) for speaker, spans in pieces.items()}
    mono_ranges = []
    fallback_reasons = set()
    multiple_speakers = len({part.speaker for part in activities}) > 1
    overlap_at_risk = False
    for part in activities:
        missing = list(_uncovered(part.start, part.end, separated.get(part.speaker, ())))
        if not missing:
            continue
        other_isolated = [bounds for speaker, spans in separated.items() if speaker != part.speaker
                          for bounds in spans]
        for left, right in missing:
            if multiple_speakers and not overlap_at_risk:
                overlap_at_risk = any(other.speaker != part.speaker and other.start < right and other.end > left
                                      for other in activities)
            for start, end, available in availability:
                a, b = max(start, left), min(end, right)
                if a >= b:
                    continue
                if len(available) >= 2:
                    fallback_reasons.add("GSS_COVERAGE")
                elif len(channels) == 1:
                    fallback_reasons.add("SINGLE_MICROPHONE")
                else:
                    fallback_reasons.add("NO_SIMULTANEOUS_AUDIO")
                for x, y in _uncovered(a, b, mono_ranges + other_isolated):
                    signal = channels[available[0]].pcm[x:y]
                    pieces[part.speaker].append((x, y, signal))
                    mono_ranges.append((x, y))
            covered = [(x, y) for x, y, _ in pieces[part.speaker]]
            lost.extend(Activity(part.speaker, a, b) for a, b in _uncovered(left, right, covered))
    if mono_ranges or lost:
        warnings.append({"code": "MONO_FALLBACK", "reasons": sorted(fallback_reasons),
                         "possible_overlap_loss": overlap_at_risk})
    return pieces, lost, warnings


def _decode(pieces, decoder, settings):
    words = defaultdict(list)
    unresolved = []
    for speaker, spans in pieces.items():
        for start, end in intervals((start, end) for start, end, _ in spans):
            # One continuous track per speaker, even when separation or transport split the phrase.
            signal = np.zeros(end - start, dtype="<i2")
            for a, b, pcm in spans:
                if start <= a and b <= end:
                    signal[a - start:b - start] = pcm
            found = transcribe(decoder, signal, start, settings.window, settings.overlap)
            if not found:
                unresolved.append(Activity(speaker, start, end))
            words[speaker].extend(found)
    return words, unresolved


def _transcribe_tracks(pieces, settings, baseline_pcm, device):
    whisper = LocalWhisper(os.environ["TOWER_STT_MODEL_PATH"], device)
    decoder = partial(whisper.timed_words, language=settings.language)
    words, missed = _decode(pieces, decoder, settings)
    conventional = None
    if baseline_pcm is not None:
        conventional = " ".join(word[2].strip() for word in transcribe(
            decoder, baseline_pcm, 0, settings.window, settings.overlap))
    return words, missed, conventional


def _transcribe_on_gpu(directory, pieces, settings, baseline_pcm):
    tracks = []
    for speaker, spans in pieces.items():
        for start, end, pcm in spans:
            name = f"whisper-{len(tracks)}.npy"
            np.save(directory / name, pcm, allow_pickle=False)
            tracks.append((speaker, start, end, name))
    if baseline_pcm is not None:
        np.save(directory / "whisper-baseline.npy", baseline_pcm, allow_pickle=False)
    job = {"tracks": tracks, "settings": asdict(settings), "baseline": baseline_pcm is not None}
    (directory / "whisper-input.json").write_text(json.dumps(job), encoding="utf-8")
    env = os.environ.copy()
    if sys.platform.startswith("linux"):
        # CTranslate2 loads these when its process starts.
        packages = Path(sysconfig.get_path("purelib")) / "nvidia"
        libraries = [str(path) for name in ("cublas", "cudnn", "cuda_nvrtc")
                     if (path := packages / name / "lib").is_dir()]
        env["LD_LIBRARY_PATH"] = os.pathsep.join(filter(None, [*libraries, env.get("LD_LIBRARY_PATH")]))
    subprocess.run([sys.executable, "-B", "-m", "tower_multichannel.pipeline", str(directory)],
                   cwd=Path(__file__).resolve().parents[1], env=env, timeout=settings.timeout, check=True)
    words, missed, baseline = json.loads((directory / "whisper-output.json").read_text(encoding="utf-8"))
    return words, [Activity(*part) for part in missed], baseline


def _whisper_child(directory):
    job = json.loads((directory / "whisper-input.json").read_text(encoding="utf-8"))
    pieces = defaultdict(list)
    with ExitStack() as files:
        def read(name):
            pcm = np.load(directory / name, allow_pickle=False, mmap_mode="r")
            files.callback(pcm._mmap.close)
            return pcm

        for speaker, start, end, name in job["tracks"]:
            pieces[speaker].append((start, end, read(name)))
        baseline_pcm = read("whisper-baseline.npy") if job["baseline"] else None
        words, missed, baseline = _transcribe_tracks(pieces, Settings(**job["settings"]), baseline_pcm, "cuda")
        result = words, [(part.speaker, part.start, part.end) for part in missed], baseline
        (directory / "whisper-output.json").write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")


def process(origin, periods, chunks, read_pcm, *, settings=None, baseline=False):
    settings = settings or Settings.from_env()
    timings = {}
    began = perf_counter()
    with TemporaryDirectory(prefix="tower-acoustic-") as temp, ExitStack() as audio_files:
        directory = Path(temp).resolve()
        channels, duration, warnings, delays = reconstruct(
            origin, periods, chunks, read_pcm, directory, max_channels=settings.max_channels,
        )
        for channel in channels:
            audio_files.callback(channel.pcm._mmap.close)
        timings["reconstruction"] = round(perf_counter() - began, 3)
        if not channels:
            if periods:
                warnings.append({"code": "NO_AUDIO"})
            return {"segments": [], "diarization": [], "speakers": 0, "warnings": warnings,
                    "channels": 0, "timings_seconds": timings}
        availability = list(regions(channels))
        union = intervals((start, end) for start, end, _ in availability)
        for start, end in periods.values():

            gaps = _uncovered(span(start, origin), span(end, origin), union)
            warnings.extend({"code": "NO_CHANNEL", "start_ms": a // 16, "end_ms": b // 16}
                            for a, b in gaps if b - a > RATE // 4)
        reference = np.memmap(directory / "reference.pcm", dtype="<i2", mode="w+", shape=(duration,))
        audio_files.callback(reference._mmap.close)
        for start, end, available in availability:
            reference[start:end] = channels[available[0]].pcm[start:end]
        write_wav(directory / "reference.wav", [reference], 0, duration)
        began = perf_counter()
        activities = global_activities(directory, settings.timeout, duration)
        timings["diarization"] = round(perf_counter() - began, 3)
        began = perf_counter()
        enhanced = []
        jobs = [] if os.environ.get("TOWER_DISABLE_GSS") == "1" else regional_jobs(directory, channels, availability, activities)
        if jobs:
            (directory / "separation.json").write_text(json.dumps(jobs), encoding="utf-8")
            try:
                run_stage("separate", directory, settings.timeout)
                enhanced = json.loads((directory / "enhanced.json").read_text(encoding="utf-8"))
            except (OSError, ValueError, PipelineError):
                LOG.warning("Falha ao executar GPU-GSS. Aplicando fallback mono.", exc_info=True)
                warnings.append({"code": "GSS_ERROR"})
        timings["separation"] = round(perf_counter() - began, 3)
        began = perf_counter()
        pieces, inaudible, degraded = _speech_tracks(directory, enhanced, jobs, channels, availability, activities)
        warnings.extend(degraded)
        if degraded:
            fallback = degraded[0]
            details = {
                "SINGLE_MICROPHONE": "áudio recebido de um único microfone",
                "NO_SIMULTANEOUS_AUDIO": "trechos sem dois microfones captando ao mesmo tempo",
                "GSS_COVERAGE": "saída do GSS não cobriu todos os trechos com dois ou mais microfones",
            }
            reasons = ", ".join(details[reason] for reason in fallback["reasons"])
            suffix = " Falas simultâneas podem ter sido perdidas." if fallback["possible_overlap_loss"] else ""
            LOG.warning("Fallback mono aplicado (%d microfones). %s.%s",
                        len(channels), reasons.capitalize() or "Há trechos de fala sem áudio disponível", suffix)
        conventional = None
        if pieces or baseline:
            device = os.environ.get("TOWER_STT_DEVICE", "cpu")
            baseline_pcm = channels[0].pcm if baseline else None
            if device == "cuda":
                try:
                    words, missed, conventional = _transcribe_on_gpu(directory, pieces, settings, baseline_pcm)
                except (OSError, subprocess.SubprocessError, ValueError) as exc:
                    LOG.warning("Whisper na GPU falhou (%s). Repetindo a transcrição na CPU.", type(exc).__name__)
                    device = "cpu"
            if device != "cuda":
                words, missed, conventional = _transcribe_tracks(pieces, settings, baseline_pcm, device)
            LOG.info("Whisper concluiu a transcrição em %s.", device.upper())
            inaudible.extend(missed)
        else:
            words = {}
        timings["transcription"] = round(perf_counter() - began, 3)
        output = {"segments": consolidate(words, activities, inaudible, threshold=settings.confidence),
                  "diarization": [{"speaker_id": part.speaker, "start_ms": part.start // 16,
                                   "end_ms": (part.end + 15) // 16} for part in activities],
                  "speakers": len({part.speaker for part in activities}), "channels": len(channels),
                  "net_audio_ms": sum(end - start for start, end in union) // 16,
                  "warnings": warnings, "timings_seconds": timings,
                  "max_ingress_delay_ms": max(delays, default=0)}
        if baseline:
            output["baseline_text"] = conventional
        return output


if __name__ == "__main__":
    _whisper_child(Path(sys.argv[1]))
