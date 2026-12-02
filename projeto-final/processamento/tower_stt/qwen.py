from base64 import b64encode
import json
from pathlib import Path
from queue import Empty, SimpleQueue
import subprocess
from threading import Thread


class QwenASR:
    """Keep the ASR model loaded in its own Python environment."""

    def __init__(self, interpreter, checkpoint, device):
        self.responses = SimpleQueue()
        runtime = Path(__file__).with_name("qwen_runtime.py")
        self.child = subprocess.Popen(
            [str(interpreter), "-I", "-B", "-u", str(runtime), str(checkpoint), device],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8",
        )
        Thread(target=self._collect, name="tower-qwen-asr", daemon=True).start()

    def _collect(self):
        with self.child.stdout as stream:
            for line in stream:
                self.responses.put(line)
        self.responses.put(None)

    def _receive(self, timeout):
        try:
            line = self.responses.get(timeout=timeout)
        except Empty as error:
            raise RuntimeError("Qwen3-ASR excedeu o tempo de resposta.") from error
        if line is None:
            raise RuntimeError("O processo Qwen3-ASR encerrou. Consulte a saída do processamento.")
        result = json.loads(line)
        if not isinstance(result, dict):
            raise RuntimeError("Resposta inválida do Qwen3-ASR.")
        return result

    def warmup(self):
        if self._receive(180).get("ready") is not True:
            raise RuntimeError("Qwen3-ASR não concluiu a inicialização.")

    def __call__(self, pcm):
        self.child.stdin.write(b64encode(pcm).decode("ascii") + "\n")
        self.child.stdin.flush()
        text = self._receive(120).get("text")
        if not isinstance(text, str):
            raise RuntimeError("Qwen3-ASR não retornou texto.")
        return text

    def close(self):
        try:
            self.child.stdin.close()
        except BrokenPipeError:
            pass
        try:
            self.child.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.child.kill()
            self.child.wait()
