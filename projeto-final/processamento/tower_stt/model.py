import os
import sysconfig
from pathlib import Path

from .incremental import RATE, Word


class LocalWhisper:
    def __init__(self, checkpoint, device="cuda"):
        path = Path(checkpoint).resolve(strict=True)
        if not (path / "model.bin").is_file() or not (path / "tokenizer.json").is_file():
            raise ValueError("Informe o diretório local do checkpoint convertido do Whisper large-v3-turbo")
        if device not in {"cuda", "cpu"}:
            raise ValueError("TOWER_STT_DEVICE deve ser cuda ou cpu")
        self.dlls = []
        if os.name == "nt" and device == "cuda":
            nvidia = Path(sysconfig.get_path("purelib")) / "nvidia"
            paths = [nvidia / name / "bin" for name in ("cublas", "cudnn", "cuda_nvrtc")]
            paths = [path for path in paths if path.is_dir()]
            os.environ["PATH"] = os.pathsep.join([*(str(path) for path in paths), os.environ.get("PATH", "")])
            self.dlls = [os.add_dll_directory(str(path)) for path in paths]
        from faster_whisper import WhisperModel

        self.model = WhisperModel(str(path), device=device, local_files_only=True,
                                  compute_type="float16" if device == "cuda" else "int8")

    def __call__(self, pcm):
        return self._decode(pcm, vad=True)

    def warmup(self):
        self._decode(bytes(4 * RATE), vad=False)

    def _decode(self, pcm, *, vad):
        return tuple(Word(start, end, text) for start, end, text, _ in self.timed_words(pcm, vad=vad))

    def timed_words(self, pcm, *, prompt=None, language="pt", vad=True):
        import numpy as np

        samples = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
        segments, _ = self.model.transcribe(
            samples, language=language, task="transcribe", beam_size=3, vad_filter=vad,
            initial_prompt=prompt or None,
            word_timestamps=True, condition_on_previous_text=False, temperature=0.0,
        )
        return tuple((round(word.start * RATE), round(word.end * RATE), word.word, word.probability)
                     for segment in segments for word in (segment.words or ()) if word.word.strip())
