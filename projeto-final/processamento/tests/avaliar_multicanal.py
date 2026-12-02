"""Run real local inference on a captured corpus and export inputs for MeetEval."""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
from threading import Event, Thread
from time import perf_counter
import wave

from ta09_metrics import error_rate, normalized
from tower_control.multichannel import RATE
from tower_multichannel.pipeline import process


def capture(manifest, root):
    origin = datetime(2026, 1, 1, tzinfo=timezone.utc)
    chunks = []
    for device, spec in enumerate(manifest["channels"], 1):
        start = origin + timedelta(milliseconds=spec.get("offset_ms", 0))
        ratio = 1 + spec.get("drift_ppm", 0.) / 1e6
        path = (root / spec["wav"]).resolve(strict=True)
        with wave.open(str(path), "rb") as mic:
            if (mic.getnchannels(), mic.getsampwidth(), mic.getframerate()) != (1, 2, RATE):
                raise ValueError(f"Esperado WAV mono PCM16 de 16 kHz: {path.name}")
            samples = mic.getnframes()
        for seq, offset in enumerate(range(0, samples, 6 * RATE)):
            frames = min(samples - offset, 6 * RATE)
            at = start + timedelta(seconds=offset * ratio / RATE)
            end = start + timedelta(seconds=(offset + frames) * ratio / RATE)
            if seq not in spec.get("omit_sequences", []):
                chunks.append({"device_id": str(device), "period": 1, "stream_id": str(device), "seq": seq,
                               "captured_at": at, "capture_end": end, "received_at": end,
                               "samples": frames, "is_last": offset + frames == samples
                               and not spec.get("disconnected", False), "file": path, "offset": offset})

    def read_pcm(row):
        with wave.open(str(row["file"]), "rb") as mic:
            mic.setpos(row["offset"])
            return mic.readframes(row["samples"])

    finish = origin + timedelta(milliseconds=manifest["duration_ms"])
    return origin, {1: (origin, finish)}, chunks, read_pcm


def vram(stop, measurements):
    while not stop.is_set():
        try:
            result = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                                    text=True, capture_output=True, check=True, timeout=3)
            measurements.append([int(line) for line in result.stdout.splitlines()])
        except (OSError, ValueError, subprocess.SubprocessError):
            return
        stop.wait(.5)


def export(directory, name, rows, *, diarization=False):
    segments = []
    for row in rows:
        if not diarization and row["text"] == "[inaudível]":
            continue
        segments.append({"session_id": "meeting", "speaker": row["speaker_id"],
                         "start_time": row["start_ms"] / 1000, "end_time": row["end_ms"] / 1000,
                         "words": "" if diarization else " ".join(normalized(row["text"]))})
    (directory / f"{name}.seglst.json").write_text(json.dumps(segments, ensure_ascii=False), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    args.output.mkdir(parents=True, exist_ok=True)
    measurements = []
    stop = Event()
    monitoring = Thread(target=vram, args=(stop, measurements), daemon=True)
    monitoring.start()
    began = perf_counter()
    try:
        result = process(*capture(manifest, args.manifest.parent), baseline=True)
    finally:
        stop.set()
        monitoring.join()
    rows = result["segments"]
    reference = sorted(manifest.get("reference", []), key=lambda row: (row["start_ms"], row["end_ms"]))
    target = normalized(" ".join(row["text"] for row in reference))
    output = {**result, "elapsed_seconds": round(perf_counter() - began, 3),
              "device_vram_peak_mib": list(map(max, zip(*measurements))) if measurements else None,
              "overlapping_entries": sum(row["overlapping"] for row in rows),
              "unresolved_entries": sum(row["low_confidence"] for row in rows)}
    if target:
        keys = [(row["speaker_id"], row["start_ms"], row["end_ms"], row["text"]) for row in rows]
        output.update(wer_mono=error_rate(target, normalized(result.get("baseline_text") or "")),
                      wer_chronological=error_rate(target, normalized(" ".join(
                          row["text"] for row in rows if row["text"] != "[inaudível]"))),
                      exact_duplicate_entries=len(keys) - len(set(keys)))
    export(args.output, "transcription", rows)
    export(args.output, "diarization", result["diarization"], diarization=True)
    if reference:
        export(args.output, "reference", reference)
    (args.output / "result.json").write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
