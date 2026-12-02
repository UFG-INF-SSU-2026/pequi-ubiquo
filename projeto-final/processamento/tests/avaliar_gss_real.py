"""Exercise the real GPU-GSS adapter with two overlapping clips and five synthetic microphones."""

import argparse
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from ta09_metrics import load_audio
from tower_multichannel.pipeline import regional_jobs, run_stage, write_wav
from tower_multichannel.reconstruct import Channel
from tower_multichannel.transcribe import Activity, RATE


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=Path)
    parser.add_argument("second", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    folder = args.output.resolve()
    folder.mkdir(parents=True, exist_ok=True)

    voices = [np.frombuffer(load_audio(path)[0], dtype="<i2").astype(np.float64)
              for path in (args.first, args.second)]
    starts = (RATE, RATE + min(len(voices[0]) // 2, 5 * RATE))
    end = max(start + len(voice) for start, voice in zip(starts, voices)) + RATE
    activities = [Activity(f"SPEAKER_{index:02d}", start, start + len(voice))
                  for index, (start, voice) in enumerate(zip(starts, voices))]
    generator = np.random.default_rng(42)
    channels = []
    for index in range(5):
        signal = generator.normal(0, 20, end)
        delays = (index * 13, (4 - index) * 17)
        gains = (.72 - .075 * index, .3 + .075 * index)
        for start, voice, delay, gain in zip(starts, voices, delays, gains):
            left = start + delay
            signal[left:left + len(voice)] += gain * voice
        pcm = signal.clip(-32768, 32767).astype("<i2")
        channels.append(Channel(str(index + 1), pcm, ((0, end),), 1.))
        write_wav(folder / f"microfone-{index + 1}.wav", [pcm], 0, end)

    jobs = regional_jobs(folder, channels, [(0, end, tuple(range(5)))], activities)
    (folder / "separation.json").write_text(json.dumps(jobs), encoding="utf-8")
    began = perf_counter()
    run_stage("separate", folder, 600)
    output = json.loads((folder / "enhanced.json").read_text(encoding="utf-8"))
    speakers = {item[1] for item in output}
    if speakers != {activity.speaker for activity in activities}:
        raise RuntimeError(f"A separação retornou apenas estes falantes: {sorted(speakers)}")
    print(json.dumps({"channels": 5, "speakers": sorted(speakers), "outputs": len(output),
                      "seconds": round(perf_counter() - began, 3)}))


if __name__ == "__main__":
    main()
