"""Run the offline Qwen3-ASR adapter from its dedicated Python environment."""

from base64 import b64decode
from contextlib import redirect_stdout
import json
import os
from pathlib import Path
import sys


def main(checkpoint, device):
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    with redirect_stdout(sys.stderr):
        import numpy as np
        import torch
        from qwen_asr import Qwen3ASRModel

        if device == "cuda" and not torch.cuda.is_available():
            raise RuntimeError("CUDA indisponível no ambiente do Qwen3-ASR.")
        checkpoint = str(Path(checkpoint).resolve(strict=True))
        model = Qwen3ASRModel.from_pretrained(
            checkpoint, device_map="cuda:0" if device == "cuda" else "cpu",
            dtype=torch.bfloat16 if device == "cuda" else torch.float32,
            max_inference_batch_size=1, max_new_tokens=160,
        )
        model.transcribe(audio=(np.zeros(16_000, dtype=np.float32), 16_000), language="Portuguese")
    print(json.dumps({"ready": True}), flush=True)
    for line in sys.stdin:
        pcm = b64decode(line.strip(), validate=True)
        if not 0 < len(pcm) <= 192_000 or len(pcm) % 2:
            raise ValueError("O Qwen3-ASR espera até 6 s de PCM16 mono a 16 kHz.")
        samples = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0
        with redirect_stdout(sys.stderr):
            result = model.transcribe(audio=(samples, 16_000), language="Portuguese")
        print(json.dumps({"text": result[0].text.strip()}), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
