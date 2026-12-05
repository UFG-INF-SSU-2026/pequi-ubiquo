"""Ambientes e modelos gerenciados pelo instalador de Processamento."""

from contextlib import contextmanager
from getpass import getpass
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from downloads import download, extract


UV = {
    "nt": ("uv-x86_64-pc-windows-msvc.zip", 15641577,
           "297b3881fe1adfb922becc2c1613202abb41dc83ea5ff43d472aa087ca1f8683"),
    "posix": ("uv-x86_64-unknown-linux-gnu.tar.gz", 17113138,
              "bf65ac1a0af10f92c522d91ac096c7c0a39657647b155577e7836c2cbbb4526c"),
}
LLAMA = {
    "nt": ("llama-b12894-bin-win-cpu-x64.zip", 25430926,
           "98ce6d0a8b081afd9fc5b89f2af9ead030fc4ea9d54957eddd778e573c7ae52f"),
    "posix": ("llama-b12894-bin-ubuntu-x64.tar.gz", 23610858,
              "6c2ac2df701df27020074f18fd2042078297250a5e40ba4e569092cef42c6a7e"),
}
LLAMA_VULKAN = {
    "nt": ("llama-b12894-bin-win-vulkan-x64.zip", 40122984,
           "75aaf4026c986f011687850d93659129a26c8febdd7a3d3d4f47ca4ff4db648b"),
    "posix": ("llama-b12894-bin-ubuntu-vulkan-x64.tar.gz", 38168185,
              "eb0e8070c52f943ddaea83cf7a4e4d29f12552d28157056dc6f771e8a55f1629"),
}
ASR_FILES = {
    "chat_template.json": (1161, "75a8cfca24f00de72d796fbfed6858fc9614ef3dabd8696684cc3bc03a9c58ff"),
    "config.json": (6194, "2e74a751548b8ad7d7526d29365ad8144c345d8b412b1152d25dc6698452712f"),
    "generation_config.json": (142, "1da527824d81e07118facff437e03f2e24a23311e3bdeb2368973fe77e5f275c"),
    "merges.txt": (1671853, "8831e4f1a044471340f7c0a83d7bd71306a5b867e95fd870f74d0c5308a904d5"),
    "model-00001-of-00002.safetensors": (
        4220320824, "a4cd1f1a04d90b757dc7f7dd26254e69a013b19e80efe590a83c6a3bde8608d6",
    ),
    "model-00002-of-00002.safetensors": (
        478200688, "6e0b9d9e09e2e0238e7ef3cc8a484ab387e91b90f1900bedf88bc92d7929ccfc",
    ),
    "model.safetensors.index.json": (64821, "f994739fe38e5210b9e3e8ce6c6307315e2ceac3cb630e7b7414d69dce520f60"),
    "preprocessor_config.json": (330, "45e120a4eda2c20c5d7f2ea9354e63536bf35e27aa573fb7cdf78017b378770d"),
    "tokenizer_config.json": (12487, "4942d005604266809309cabc9f4e9cb89ce855d59b14681fdc0e1cc62ea26c4c"),
    "vocab.json": (2776833, "ca10d7e9fb3ed18575dd1e277a2579c16d108e32f27439684afa0e10b1440910"),
}
MINUTES_FILES = {
    "qwen2.5-7b-instruct-q4_k_m-00001-of-00002.gguf": (
        3993201344, "dfce12e3862a5283ccfb88221b48480e58745165de856439950d0f22590580db",
    ),
    "qwen2.5-7b-instruct-q4_k_m-00002-of-00002.gguf": (
        689872288, "539cf93f78e887edea1c04e2d7d8cdaca9d01dae9c9025bcb8accbe29df3d72a",
    ),
}


def executable(name):
    return name + ".exe" if os.name == "nt" else name


def python_path(venv):
    return venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


@contextmanager
def preparation_lock(data):
    data.mkdir(parents=True, exist_ok=True)
    with (data / "preparacao.lock").open("a+b") as lock:
        if os.name == "nt":
            import msvcrt

            lock.seek(0)
            try:
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as error:
                raise RuntimeError("Já há uma preparação do Processamento em execução.") from error
        else:
            import fcntl

            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as error:
                raise RuntimeError("Já há uma preparação do Processamento em execução.") from error
        yield


def uv_executable(root):
    tool = root / "ferramentas" / executable("uv")
    if not tool.is_file():
        tool = os.environ.get("TOWER_UV_PATH") or shutil.which("uv")
        if not tool:
            raise RuntimeError("Use o uv incluído no instalador, ou configure TOWER_UV_PATH na árvore de trabalho.")
    return str(tool)


def uv_environment(data):
    return {
        **os.environ,
        "UV_CACHE_DIR": str(data / "runtime" / "cache"),
        "UV_PYTHON_INSTALL_DIR": str(data / "runtime" / "python"),
        "UV_PYTHON_PREFERENCE": "only-managed",
        "UV_SYSTEM_CERTS": "true",
        "UV_HTTP_TIMEOUT": "120",
    }


def uv_run(root, data, *args):
    return subprocess.run([uv_executable(root), "--no-config", *args], check=True, env=uv_environment(data))


def create_runtime_venv(root, data, venv):
    if os.name != "nt":
        uv_run(root, data, "venv", "--allow-existing", "--python", "3.12", str(venv))
        return
    env = {
        **uv_environment(data),
        "TOWER_BOOTSTRAP": str(Path(__file__).with_name("bootstrap-python.cmd")),
        "TOWER_PYTHON_ENV": str(venv),
        "TOWER_PYTHON_VERSION": "3.12",
        "TOWER_UV": uv_executable(root),
    }
    subprocess.run('cmd.exe /d /s /c ""%TOWER_BOOTSTRAP%""', env=env, check=True)


def install_requirements(root, data, interpreter, names):
    files = [root / name for name in names]
    fingerprint = sha256(b"\0".join(file.read_bytes() for file in files)).hexdigest()
    stamp = interpreter.parent.parent / f"requisitos-{fingerprint}"
    if not stamp.is_file():
        print("Instalando dependências do Processamento...", flush=True)
        requirements = [argument for file in files for argument in ("-r", str(file))]
        uv_run(root, data, "pip", "install", "--python", str(interpreter), *requirements)
        stamp.touch()


def model(data, repo, revision, files):
    directory = data / "modelos" / repo.split("/")[-1].lower() / revision
    stamp = directory / "verificado.json"
    records = {}
    try:
        candidate = json.loads(stamp.read_bytes())
        if isinstance(candidate, dict):
            records = candidate
    except (OSError, ValueError):
        pass
    verified = {}
    for name, (size, digest) in files.items():
        path = directory / name
        if not path.is_file() or records.get(name) != [path.stat().st_mtime_ns, size, digest] or path.stat().st_size != size:
            try:
                download(f"https://huggingface.co/{repo}/resolve/{revision}/{name}?download=true", path, size, digest)
            except OSError as error:
                raise RuntimeError(f"Falha ao baixar {repo}/{name}. Verifique a internet e execute novamente: {error}") from error
        verified[name] = [path.stat().st_mtime_ns, size, digest]
    if records != verified:
        pending = stamp.with_suffix(".tmp")
        pending.write_text(json.dumps(verified), encoding="utf-8")
        pending.replace(stamp)
    return directory


def llama_server(data, *, gpu=False):
    name, size, digest = (LLAMA_VULKAN if gpu else LLAMA)[os.name]
    folder = data / "runtime" / ("llama-b12894-vulkan" if gpu else "llama-b12894")
    server_name = executable("llama-server")
    location = folder / "servidor.txt"
    if location.is_file():
        server = folder / location.read_text(encoding="utf-8")
        if server.is_file():
            return server
    archive = data / "runtime" / "downloads" / name
    download(f"https://github.com/ggml-org/llama.cpp/releases/download/b12894/{name}", archive, size, digest)
    with TemporaryDirectory(dir=folder.parent) as staging:
        unpacked = Path(staging) / "llama"
        unpacked.mkdir()
        extract(archive, unpacked)
        server = next(unpacked.rglob(server_name), None)
        if server is None:
            raise RuntimeError("O pacote do llama.cpp não contém o servidor esperado.")
        relative = server.relative_to(unpacked)
        (unpacked / location.name).write_text(relative.as_posix(), encoding="utf-8")
        if folder.exists():
            shutil.rmtree(folder)
        unpacked.rename(folder)
    archive.unlink()
    return folder / relative


def default_device():
    binary = shutil.which("nvidia-smi")
    if binary:
        try:
            result = subprocess.run([binary, "-L"], capture_output=True, text=True, timeout=10)
            if result.returncode == 0 and "GPU " in result.stdout:
                return "cuda"
        except (OSError, subprocess.TimeoutExpired):
            pass
    return "cpu"


def install_windows_dependency(name, package):
    winget = shutil.which("winget")
    if not winget:
        raise RuntimeError(f"Instale ou atualize o Instalador de Aplicativo (WinGet) pela Microsoft Store "
                           f"para o Tower AI poder instalar {name}.")
    print(f"Instalando {name}. Acompanhe as solicitações do Windows.", flush=True)
    result = subprocess.run([winget, "install", "--id", package, "--exact", "--source", "winget", "--interactive"])
    if result.returncode:
        raise RuntimeError(f"A instalação de {name} não foi concluída (WinGet: {result.returncode}). "
                           "Se o Windows pedir uma reinicialização, conclua-a e abra o Tower AI novamente.")


def windows_cpp_runtime():
    import ctypes

    for library in ("msvcp140.dll", "vcruntime140.dll", "vcruntime140_1.dll"):
        try:
            ctypes.WinDLL(library)
        except OSError:
            install_windows_dependency("Microsoft Visual C++ Redistributable", "Microsoft.VCRedist.2015+.x64")
            return


def asr_environment(root, data, device):
    variant = "cu128" if device == "cuda" else "cpu"
    # Este nome isola os ambientes quando a versão fixada ou o dispositivo mudam.
    venv = data / "runtime" / f"qwen-asr-0.0.6-torch-2.11.0-{variant}"
    interpreter = python_path(venv)
    stamp = venv / "instalado"
    if stamp.is_file() and interpreter.is_file():
        return interpreter
    print(f"Preparando Python e Qwen3-ASR ({device.upper()})...", flush=True)
    create_runtime_venv(root, data, venv)
    uv_run(root, data, "pip", "install", "--python", str(interpreter), "--index",
           f"https://download.pytorch.org/whl/{variant}", f"torch==2.11.0+{variant}", f"torchaudio==2.11.0+{variant}")
    uv_run(root, data, "pip", "install", "--python", str(interpreter), "qwen-asr==0.0.6")
    subprocess.run([str(interpreter), "-B", "-c", "import qwen_asr, torch"], check=True)
    stamp.touch()
    return interpreter


def prepare_models(root, data, device):
    if os.name == "nt":
        windows_cpp_runtime()
    interpreter = asr_environment(root, data, device)
    if device == "cuda":
        available = subprocess.run([str(interpreter), "-B", "-c",
                                    "import sys, torch; sys.exit(not torch.cuda.is_available())"])
        if available.returncode:
            print("O PyTorch não conseguiu usar CUDA. Preparando a execução em CPU.", flush=True)
            device = "cpu"
            interpreter = asr_environment(root, data, device)
    asr = model(data, "Qwen/Qwen3-ASR-1.7B", "7278e1e70fe206f11671096ffdd38061171dd6e5", ASR_FILES)
    gguf, llama = minutes_models(data)
    return asr, interpreter, gguf, llama, device


def minutes_models(data):
    gguf = model(data, "Qwen/Qwen2.5-7B-Instruct-GGUF", "bb5d59e06d9551d752d08b292a50eb208b07ab1f", MINUTES_FILES)
    return gguf / next(iter(MINUTES_FILES)), llama_server(data)


GSS_ARCHIVE = "https://github.com/desh2608/gss/archive/10fad18cae85e2e4342c77421abc70c9c5da23ed.zip"
PYANNOTE_REPO = "pyannote/speaker-diarization-community-1"


def checkpoint(data, destination, *, repo, revision=None, files):
    from huggingface_hub import snapshot_download
    from huggingface_hub.errors import GatedRepoError

    if not all((destination / name).is_file() for name in files):
        print(f"Baixando os pesos de {repo} na primeira execução...", flush=True)
        options = {"revision": revision, "local_dir": destination, "cache_dir": data / "runtime" / "hf",
                   "allow_patterns": list(files)}
        try:
            snapshot_download(repo, **options)
        except GatedRepoError as error:
            message = ("Aceite as condições do Community-1 em https://huggingface.co/" + PYANNOTE_REPO +
                       " e crie um token de leitura em https://huggingface.co/settings/tokens.")
            if not sys.stdin.isatty():
                raise RuntimeError(message + " Configure HF_TOKEN no terminal e abra de novo.") from error
            print(message, flush=True)
            token = getpass("Token de leitura do Hugging Face (Enter para interromper): ").strip()
            if not token:
                raise RuntimeError("Preparação interrompida. Abra o Tower AI novamente depois do aceite.") from error
            try:
                snapshot_download(repo, token=token, **options)
            except GatedRepoError as denied:
                raise RuntimeError("O Hugging Face recusou o acesso. Confira o aceite e o token.") from denied
    if not all((destination / name).is_file() for name in files):
        raise ValueError(f"Checkpoint incompleto em {destination}.")
    return destination.resolve()


def acoustic_environment(root, data, kind):
    requirements = root / f"requirements-{kind}.txt"
    fingerprint = sha256(requirements.read_bytes()).hexdigest()[:12]
    venv = data / "runtime" / f"{kind}-torch-2.8-r2-{fingerprint}"
    interpreter = python_path(venv)
    stamp = venv / "instalado"
    if not stamp.is_file() or not interpreter.is_file():
        print(f"Preparando o ambiente local de {kind}...", flush=True)
        create_runtime_venv(root, data, venv)
        uv_run(root, data, "pip", "install", "--python", str(interpreter), "--index-strategy", "unsafe-best-match",
               "--index", "https://download.pytorch.org/whl/cpu", "torch==2.8.0+cpu", "torchaudio==2.8.0+cpu",
               "-r", str(requirements))
        if kind == "gss":
            uv_run(root, data, "pip", "install", "--python", str(interpreter), "--no-build-isolation", "--no-deps",
                   f"gss @ {GSS_ARCHIVE}")
        code = ("from pyannote.audio import Pipeline" if kind == "diarization" else
                "import cupy; from gss.core.enhancer import get_enhancer; cupy.zeros(1)")
        code = "import torch; assert torch.__version__ == '2.8.0+cpu'; " + code
        subprocess.run([str(interpreter), "-B", "-c", code], check=True)
        stamp.touch()
    return interpreter


def prepare_multichannel(root, data, env, interpreter, whisper, *, manage_minutes, device=None):
    model_dir = data / "modelos"
    gpu = device != "cpu" and (device == "cuda" or default_device() == "cuda")
    whisper_gpu = gpu and (manage_minutes or device == "cuda")
    env["TOWER_STT_DEVICE"] = "cuda" if whisper_gpu else "cpu"
    env["TOWER_DISABLE_GSS"] = "1" if device == "cpu" or not (gpu or env.get("TOWER_GSS_PYTHON")) else "0"
    if device == "cpu":
        env["TOWER_PYANNOTE_DEVICE"] = "cpu"
    community = env.get("TOWER_PYANNOTE_MODEL_PATH")
    community_files = ("config.yaml", "segmentation/pytorch_model.bin", "embedding/pytorch_model.bin",
                       "plda/plda.npz", "plda/xvec_transform.npz")
    with preparation_lock(data):
        if os.name == "nt" and (root / "ferramentas").is_dir():
            windows_cpp_runtime()
        if (root / "ferramentas").is_dir():
            install_requirements(root, data, interpreter, ["requirements.txt", "requirements-amqp.txt",
                                 "requirements-minutes.txt", "requirements-stt.txt"])
            if whisper_gpu:
                try:
                    install_requirements(root, data, interpreter, ["requirements-stt-cuda.txt"])
                except (OSError, subprocess.CalledProcessError):
                    print("Dependências CUDA do Whisper indisponíveis. Usando CPU nesta execução.", flush=True)
                    env["TOWER_STT_DEVICE"] = "cpu"
        if community:
            community = Path(community).resolve(strict=True)
            if not all((community / name).is_file() for name in community_files):
                raise ValueError(f"Informe o diretório completo do Community-1 em {community}.")
        else:
            community = checkpoint(data, model_dir / "speaker-diarization-community-1", repo=PYANNOTE_REPO,
                                   revision="3533c8cf8e369892e6b79ff1bf80f7b0286a54ee", files=community_files)
        env["TOWER_PYANNOTE_MODEL_PATH"] = str(community)
        if not env.get("TOWER_PYANNOTE_PYTHON"):
            env["TOWER_PYANNOTE_PYTHON"] = str(acoustic_environment(root, data, "diarization"))
        if not env.get("TOWER_GSS_PYTHON") and gpu:
            try:
                env["TOWER_GSS_PYTHON"] = str(acoustic_environment(root, data, "gss"))
            except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
                print(f"GPU-GSS indisponível ({type(error).__name__}). "
                      "A separação poderá cair para canal único.", flush=True)
                env["TOWER_DISABLE_GSS"] = "1"
        if whisper is None:
            configured = env.get("TOWER_STT_MODEL_PATH")
            whisper = Path(configured) if configured else checkpoint(
                data, model_dir / "faster-whisper-large-v3-turbo", repo="dropbox-dash/faster-whisper-large-v3-turbo",
                revision="0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf",
                files=("config.json", "model.bin", "tokenizer.json", "preprocessor_config.json", "vocabulary.json"),
            )
        whisper = whisper.resolve(strict=True)
        if not (whisper / "model.bin").is_file() or not (whisper / "tokenizer.json").is_file():
            raise ValueError(f"Informe o checkpoint convertido do Whisper em {whisper}.")
        qwen, llama = minutes_models(data) if manage_minutes else (None, None)
        if manage_minutes and gpu:
            try:
                env["TOWER_MINUTES_GPU_SERVER"] = str(llama_server(data, gpu=True))
            except (OSError, RuntimeError, ValueError):
                print("Pacote Vulkan do Qwen indisponível. A síntese usará CPU.", flush=True)
        return whisper, qwen, llama


def start_model_server(qwen, llama, cleanup):
    from tower_minutes.runtime import model_server

    return cleanup.enter_context(model_server(qwen, llama))
