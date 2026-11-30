import math
import re
import time
import wave
from hashlib import file_digest


REFERENCE = ("Reunião semanal do projeto. Decidimos publicar o manual na sexta-feira. "
             "A Ana vai revisar o manual até quinta-feira. Bruno vai testar o aplicativo até quarta-feira.")


def load_audio(path):
    import numpy as np

    with wave.open(str(path), "rb") as wav:
        if wav.getsampwidth() != 2:
            raise ValueError("Corpus deve usar WAV PCM16")
        rate = wav.getframerate()
        mono = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").reshape(-1, wav.getnchannels()).mean(axis=1)
    if rate != 16000:
        mono = np.interp(np.arange(round(len(mono) * 16000 / rate)) * rate / 16000, np.arange(len(mono)), mono)
    # Start time is the first 10 ms frame above the deterministic onset threshold.
    onset = next(start for start in range(0, len(mono), 160) if np.max(np.abs(mono[start:start + 160])) > 164)
    return mono[onset:].astype("<i2").tobytes(), onset / 16


def adb_clock(adb, serial):
    probes = []
    for _ in range(7):
        start = time.time_ns() / 1e6
        device = int(adb(serial, "shell", "date", "+%s%3N").strip())
        end = time.time_ns() / 1e6
        probes.append((end - start, device - (start + end) / 2))
    round_trip, offset = min(probes)
    return {"offset_ms": round(offset, 2), "uncertainty_ms": round(round_trip / 2, 2)}


def distribution(values):
    if not values:
        return None
    values = sorted(values)
    return {"n": len(values), "p50": round(values[math.ceil(len(values) * .5) - 1], 2),
            "p95": round(values[math.ceil(len(values) * .95) - 1], 2), "max": round(values[-1], 2)}


def normalized(text):
    return re.findall(r"[^\W_]+", text.casefold(), re.UNICODE)


def error_rate(reference, hypothesis):
    row = list(range(len(hypothesis) + 1))
    for index, left in enumerate(reference, 1):
        previous, row = row, [index]
        for column, right in enumerate(hypothesis, 1):
            row.append(min(row[-1] + 1, previous[column] + 1, previous[column - 1] + (left != right)))
    return round(row[-1] / len(reference), 4)


def file_hash(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def summarize(adb_stdout, starts, clock, final_rows, runtime, waveform, timings):
    drawn = [tuple(map(int, match.groups())) for match in re.finditer(
        r"tower_metric=(\d+) (\d+) (\d+) (\d+)", adb_stdout,
    )]
    first, continuous = {}, []
    for version, revision, source_ms, display in drawn:
        since_onset = display - clock["offset_ms"] - starts[version]
        if version not in first:
            first[version] = since_onset
        else:
            continuous.append(since_onset - source_ms)
    errors = []
    for version, text in final_rows:
        words = normalized(text)
        ref = normalized(REFERENCE)
        errors.append({"turn": version, "text": text, "wer": error_rate(ref, words),
                       "cer": error_rate("".join(ref), "".join(words))})
    worker = [tuple(map(float, match.groups())) for line in timings for match in re.finditer(
        r"wait_ms=([\d.]+) infer_ms=([\d.]+) publish_ms=([\d.]+) unsettled_ms=(\d+) broker_backlog=(\d+)", line,
    )]
    return {
        "corpus": waveform, "runtime": runtime, "clock": clock,
        "first_partial_ms": distribution(list(first.values())), "continuous_display_ms": distribution(continuous),
        "first_by_turn_ms": {key: round(value, 2) for key, value in first.items()},
        "partial_revisions_rendered": len(drawn), "worker_wait_ms": distribution([entry[0] for entry in worker]),
        "worker_inference_ms": distribution([entry[1] for entry in worker]),
        "worker_publish_ms": distribution([entry[2] for entry in worker]),
        "worker_unsettled_audio_ms": distribution([entry[3] for entry in worker]),
        "broker_backlog_messages": distribution([entry[4] for entry in worker]),
        "final_errors": errors,
    }
