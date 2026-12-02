from collections import defaultdict
from dataclasses import dataclass

import numpy as np

from tower_control.multichannel import RATE


@dataclass(frozen=True)
class Channel:
    device: str
    pcm: np.ndarray
    coverage: tuple
    score: float


def sample(seconds):
    return round(seconds * RATE)


def span(instant, origin):
    return sample((instant - origin).total_seconds())


def intervals(ranges):
    merged = []
    for start, end in sorted(ranges):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return tuple(merged)


def reconstruct(origin, periods, chunks, read_pcm, directory, *, max_channels):
    streams = defaultdict(list)
    for chunk in chunks:
        streams[chunk["device_id"], chunk["period"], chunk["stream_id"]].append(chunk)
    duration = max((span(end, origin) for _, end in periods.values()), default=0)
    by_device = defaultdict(list)
    warnings = []
    delays = []
    for (device, version, stream), rows in streams.items():
        rows.sort(key=lambda row: row["seq"])
        expected = 0
        for row in rows:
            if row["seq"] > expected:
                warnings.append({"code": "MISSING_CHUNKS", "device": device, "stream": stream,
                                 "first_seq": expected, "last_seq": row["seq"] - 1})
            expected = row["seq"] + 1
            delays.append(max(0, round((row["received_at"] - row["capture_end"]).total_seconds() * 1000)))
        if not rows[-1]["is_last"]:
            warnings.append({"code": "UNKNOWN_TAIL", "device": device, "stream": stream})
        timed = [row for row in rows if row["samples"]]
        if timed:
            by_device[device].append((version, stream, timed))
    if not duration or not by_device:
        return [], duration, warnings, delays

    ranked = sorted(by_device, key=lambda device: (-sum(
        row["samples"] for _, _, rows in by_device[device] for row in rows
    ), device))
    if len(ranked) > max_channels:
        warnings.append({"code": "CHANNEL_LIMIT", "count": len(ranked) - max_channels})
    channels = []
    for index, device in enumerate(ranked[:max_channels]):
        pcm = np.memmap(directory / f"channel-{index}.pcm", dtype="<i2", mode="w+", shape=(duration,))
        coverage = []
        levels = []
        by_device[device].sort(key=lambda stream: stream[2][0]["captured_at"])
        for version, stream, rows in by_device[device]:
            period_start, period_end = (span(t, origin) for t in periods[version])
            starts = np.array([span(row["captured_at"], origin) for row in rows])
            block_samples = rows[0].get("block_samples", 6 * RATE)
            nominal = np.array([row["seq"] * block_samples for row in rows])
            ratios = [(span(row["capture_end"], origin) - start) / row["samples"]
                      for row, start in zip(rows, starts) if row["samples"] == block_samples]
            # Clock observations are noisy. Bound the fitted rate and use a robust epoch per stream.
            ratio = float(np.clip(np.median(ratios), .995, 1.005)) if ratios else 1.0
            intercept = float(np.median(starts - nominal * ratio))
            for row, offset, observed in zip(rows, nominal, starts):
                values = np.frombuffer(read_pcm(row), dtype="<i2")
                fitted = round(intercept + offset * ratio)
                start = fitted
                if abs(start - observed) > RATE // 4:
                    warnings.append({"code": "CLOCK_DISCONTINUITY", "device": device, "stream": stream,
                                     "seq": row["seq"]})
                    start = int(observed)
                end = round(intercept + (offset + len(values)) * ratio) + (start - fitted)
                left, right = max(start, period_start, 0), min(end, period_end, duration)
                if left >= right:
                    continue
                if right - left == len(values) and abs(ratio - 1.0) < 1e-6:
                    adjusted = values
                else:
                    adjusted = np.interp(np.arange(left - start, right - start) / ratio,
                                         np.arange(len(values)), values).astype("<i2")
                pcm[left:right] = adjusted
                coverage.append((left, right))
                signal = values.astype(np.float32) / 32768
                rms = float(np.sqrt(np.mean(signal ** 2)))
                clip = float(np.mean(np.abs(signal) >= .99))
                levels.append((rms, clip))
        if not coverage:
            continue
        rms, clipped = np.asarray(levels).T
        active = rms[rms > .001]
        # Penalize clipping and prefer useful energy above the observed noise floor.
        score = (float(np.percentile(active, 85)) / max(.002, float(np.percentile(rms, 20)))
                 if len(active) else 0.0) * max(0., 1.0 - 20 * float(np.mean(clipped)))
        channels.append(Channel(device, pcm, intervals(coverage), score))
    channels.sort(key=lambda channel: (-sum(end - start for start, end in channel.coverage),
                                       -channel.score, channel.device))
    return channels, duration, warnings, delays


def regions(channels):
    boundaries = defaultdict(list)
    for index, channel in enumerate(channels):
        for start, end in channel.coverage:
            boundaries[start].append((index, True))
            boundaries[end].append((index, False))
    active = set()
    previous = 0
    for at, changes in sorted(boundaries.items()):
        if at > previous and active:
            yield previous, at, tuple(sorted(active))
        for index, present in changes:
            if present:
                active.add(index)
            else:
                active.remove(index)
        previous = at


def drift_from_audio(reference, target, start, end):
    # Estimate a change in lag only. The intercept includes physical arrival-time differences.
    step, window, max_lag = 20 * RATE, 2 * RATE, RATE // 10
    observations = []
    for position in range(start, end - window + 1, step):
        first = np.asarray(reference[position:position + window], dtype=np.float32)
        second = np.asarray(target[position:position + window], dtype=np.float32)
        if min(np.std(first), np.std(second)) < 32:
            continue
        size = 2 * window
        cross = np.fft.rfft(first - first.mean(), size) * np.fft.rfft(second - second.mean(), size).conj()
        correlation = np.fft.irfft(cross / np.maximum(np.abs(cross), 1e-9), size)
        near = np.abs(np.r_[correlation[-max_lag:], correlation[:max_lag + 1]])
        peak = int(np.argmax(near))
        if near[peak] > .08:
            observations.append((position, peak - max_lag))
    if len(observations) < 3:
        return 0.
    times, lags = np.asarray(observations, dtype=float).T
    slope, intercept = np.polyfit(times - start, lags, 1)
    residuals = lags - (intercept + slope * (times - start))
    if abs(slope) > .002 or np.max(np.abs(residuals)) > 8 or abs(slope) * (end - start) < 2:
        return 0.
    return float(slope)
