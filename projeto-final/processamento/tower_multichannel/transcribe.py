from collections import defaultdict
from dataclasses import dataclass
import re

import numpy as np

from tower_control.multichannel import RATE


@dataclass(frozen=True)
class Activity:
    speaker: str
    start: int
    end: int


def _word_key(text):
    return re.sub(r"[^\w]", "", text.casefold())


def transcribe(decoder, signal, start, window, overlap):
    accepted = []
    step = window - overlap
    context = ""
    for offset in range(0, len(signal), step):
        audio = signal[offset:offset + window]
        last = offset + len(audio) >= len(signal)
        left = offset + (overlap // 2 if offset else 0)
        right = offset + len(audio) - (overlap - overlap // 2 if not last else 0)
        decoded = decoder(audio.astype("<i2", copy=False).tobytes(), prompt=context)
        for a, b, word, confidence in decoded:
            a, b = max(0, a), min(len(audio), b)
            if a >= b or not left <= offset + (a + b) // 2 < right:
                continue
            absolute = start + offset + a, start + offset + b, word, confidence
            if accepted and absolute[0] < accepted[-1][1] and _word_key(word) == _word_key(accepted[-1][2]):
                if confidence > accepted[-1][3]:
                    accepted[-1] = absolute
            else:
                accepted.append(absolute)
        context = " ".join(item[2].strip() for item in accepted[-20:])
        if last:
            break
    return accepted


def consolidate(words, activities, unresolved, *, threshold):
    entries = []
    for speaker, items in words.items():
        group = []
        for item in sorted(items):
            if group and (item[0] - group[-1][1] > RATE * .6 or
                          group[-1][2].rstrip().endswith((".", "!", "?")) or
                          item[1] - group[0][0] > 24 * RATE):
                entries.append(_entry(speaker, group, threshold))
                group = []
            group.append(item)
        if group:
            entries.append(_entry(speaker, group, threshold))
    for part in unresolved:
        entries.append({"speaker_id": part.speaker, "start_ms": part.start // 16,
                        "end_ms": (part.end + 15) // 16, "text": "[inaudível]",
                        "confidence": None, "low_confidence": True})
    by_speaker = defaultdict(list)
    for part in activities:
        by_speaker[part.speaker].append((part.start, part.end))
    for entry in entries:
        entry["overlapping"] = any(
            entry["start_ms"] * 16 < end and entry["end_ms"] * 16 > start
            for speaker, spans in by_speaker.items() if speaker != entry["speaker_id"] for start, end in spans
        )
    entries.sort(key=lambda entry: (entry["start_ms"], entry["end_ms"], entry["speaker_id"]))
    return entries


def _entry(speaker, words, threshold):
    confidence = float(sum(word[3] for word in words) / len(words))
    return {"speaker_id": speaker, "start_ms": words[0][0] // 16,
            "end_ms": (max(word[1] for word in words) + 15) // 16,
            "text": re.sub(r"\s+([,.;:!?])", r"\1", " ".join(word[2].strip() for word in words)),
            "confidence": round(confidence, 4), "low_confidence": confidence < threshold}
