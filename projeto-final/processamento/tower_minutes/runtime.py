from contextlib import contextmanager
from functools import partial
import json
import logging
import os
import socket
import subprocess
import time
from urllib.request import ProxyHandler, build_opener

from .model import LocalMinutes, ModelError, build_document


LOG = logging.getLogger(__name__)


def _vulkan_device(binary):
    try:
        devices = subprocess.run([str(binary), "--list-devices"], capture_output=True, text=True,
                                 errors="replace", timeout=10, check=True)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ModelError("Não foi possível consultar o dispositivo Vulkan do Qwen.") from exc
    for line in (devices.stdout + "\n" + devices.stderr).splitlines():
        name, _, description = line.strip().partition(":")
        if name.startswith("Vulkan") and name[6:].isdigit() and "NVIDIA" in description.upper():
            return name
    raise ModelError("O llama.cpp não encontrou uma GPU NVIDIA via Vulkan.")


@contextmanager
def model_server(checkpoint, binary, *, gpu=False):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = str(listener.getsockname()[1])
    url = f"http://127.0.0.1:{port}"
    command = [str(binary), "--model", str(checkpoint), "--host", "127.0.0.1", "--port", port,
               "--ctx-size", "8192", "--alias", "qwen2.5-7b-instruct", "--threads", "8",
               "--gpu-layers", "all" if gpu else "0"]
    if gpu:
        command.extend(("--device", _vulkan_device(binary)))
    process = subprocess.Popen(command, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0)
    try:
        http = build_opener(ProxyHandler({}))
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise ModelError(f"O servidor do Qwen encerrou com código {process.returncode}.")
            try:
                with http.open(url + "/health", timeout=2) as response:
                    if json.load(response).get("status") == "ok":
                        break
            except (OSError, ValueError):
                pass
            time.sleep(.5)
        else:
            raise ModelError("O servidor do Qwen excedeu o prazo de inicialização.")
        yield url, process
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


class ManagedMinutes:
    def __init__(self, checkpoint, cpu_binary, gpu_binary=None):
        self.checkpoint = checkpoint
        self.cpu_binary = cpu_binary
        self.gpu_binary = gpu_binary

    def build(self, references, losses, *, multichannel):
        if references and self.gpu_binary:
            try:
                return self._build(references, losses, multichannel, self.gpu_binary, gpu=True)
            except (ModelError, OSError) as exc:
                LOG.warning("Qwen na GPU falhou (%s). Repetindo a síntese na CPU.", type(exc).__name__)
        try:
            return self._build(references, losses, multichannel, self.cpu_binary, gpu=False)
        except OSError as exc:
            raise ModelError("Não foi possível iniciar ou encerrar o Qwen local.") from exc

    def _build(self, references, losses, multichannel, binary, *, gpu):
        if not references:
            return build_document(references, None, losses, multichannel=multichannel)
        with model_server(self.checkpoint, binary, gpu=gpu) as (url, _):
            LOG.info("Qwen iniciado em %s para a síntese da ata.", "GPU" if gpu else "CPU")
            model = partial(LocalMinutes(url), multichannel=multichannel)
            return build_document(references, model, losses, multichannel=multichannel)
