"""Isolated inference entry points. Each acoustic stage releases its runtime on exit."""
import json
import os
from pathlib import Path
import sys
import traceback
import warnings
import wave


def diarize(directory):
    import numpy as np
    import torch
    # The pipeline below receives PCM from wave, so it never uses Pyannote's file decoder.
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message=r"\s*torchcodec is not installed correctly so built-in audio decoding will fail\.",
                                category=UserWarning, module=r"pyannote\.audio\.core\.io")
        from pyannote.audio import Pipeline

    checkpoint = Path(os.environ["TOWER_PYANNOTE_MODEL_PATH"]).resolve(strict=True)
    if not (checkpoint / "config.yaml").is_file():
        raise ValueError("Checkpoint local do Pyannote incompleto")
    pipeline = Pipeline.from_pretrained(str(checkpoint))
    pipeline.to(torch.device(os.environ.get("TOWER_PYANNOTE_DEVICE", "cpu")))
    with wave.open(str(directory / "reference.wav"), "rb") as recording:
        samples = np.frombuffer(recording.readframes(recording.getnframes()), dtype="<i2")
        waveform = torch.from_numpy(samples.astype(np.float32) / 32768).unsqueeze(0)
        result = pipeline({"waveform": waveform, "sample_rate": recording.getframerate()}).speaker_diarization
    (directory / "diarization.json").write_text(json.dumps([
        [label, part.start, part.end] for part, _, label in result.itertracks(yield_label=True)
    ]), encoding="utf-8")


def separate(directory):
    import numpy as np
    import soundfile as sf
    from gss.core.enhancer import get_enhancer
    from lhotse import CutSet, Recording, SupervisionSet
    from lhotse.utils import fastcopy

    jobs = json.loads((directory / "separation.json").read_text(encoding="utf-8"))
    output = []
    for job in jobs:
        identity = job["id"]
        path = directory / identity
        try:
            cut = Recording.from_file(path / "input.wav", recording_id=identity).to_cut()
            cut.supervisions = [
                fastcopy(s, channel=cut.channel) for s in SupervisionSet.from_rttm(path / "activity.rttm")
            ]
            cuts = CutSet.from_cuts([cut])
            targets = cuts.trim_to_supervisions(keep_overlapping=False, keep_all_channels=True)
            targets = CutSet.from_cuts(target for target in targets.cut_into_windows(duration=12.0)
                                      if target.duration >= .1)
            if not len(targets):
                continue
            enhancer = get_enhancer(cuts=cuts, context_duration=8, bss_iterations=10,
                                    activity_garbage_class=True)
            errors, _ = enhancer.enhance_cuts(targets, path, max_batch_duration=12,
                                               max_batch_cuts=1, num_buckets=1, num_workers=1)
            if errors:
                continue
            for target in targets:
                speaker = target.supervisions[0].speaker
                stem = f"{identity}-{speaker}-{round(100 * target.start):06d}_{round(100 * target.end):06d}"
                pcm, rate = sf.read(path / identity / (stem + ".flac"), dtype="int16")
                expected = round(target.duration * rate)
                if (rate != 16_000 or pcm.ndim != 1 or not len(pcm) or abs(len(pcm) - expected) > 160
                        or not np.any(pcm) or np.mean(np.abs(pcm.astype(np.int32)) >= 32700) > .15):
                    continue
                name = f"{identity}/{stem}.npy"
                np.save(directory / name, pcm, allow_pickle=False)
                output.append([identity, speaker, round(target.start * rate), name])
        except Exception as exc:
            print(f"GSS {identity}: {type(exc).__name__}", file=sys.stderr)
            traceback.print_exc()
    (directory / "enhanced.json").write_text(json.dumps(output), encoding="utf-8")


if __name__ == "__main__":
    {"diarize": diarize, "separate": separate}[sys.argv[1]](Path(sys.argv[2]))
