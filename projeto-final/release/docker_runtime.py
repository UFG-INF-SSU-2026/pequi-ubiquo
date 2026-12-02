"""Prepara o Docker necessário aos dois serviços distribuídos."""

import os
from pathlib import Path
import shutil
import subprocess
import time


def _find_windows_docker():
    if binary := shutil.which("docker"):
        return Path(binary)
    locations = (
        Path(os.environ["LOCALAPPDATA"]) / "Programs/DockerDesktop/resources/bin",
        Path(os.environ.get("ProgramW6432", os.environ["ProgramFiles"])) / "Docker/Docker/resources/bin",
    )
    for directory in locations:
        if (binary := directory / "docker.exe").is_file():
            os.environ["PATH"] = str(directory) + os.pathsep + os.environ["PATH"]
            return binary
    return None


def _start_windows_docker():
    from provision import install_windows_dependency

    binary = _find_windows_docker()
    if binary is None:
        install_windows_dependency("Docker Desktop", "Docker.DockerDesktop")
        binary = _find_windows_docker()
        if binary is None:
            raise RuntimeError("Conclua a instalação do Docker Desktop e reabra o terminal do Tower AI.")
    status = _docker_status()
    if status is not None:
        return status
    desktop = binary.resolve().parent.parent.parent / "Docker Desktop.exe"
    print("Aguardando o Docker Desktop iniciar...", flush=True)
    if desktop.is_file():
        os.startfile(desktop)
    else:
        subprocess.run(["docker", "desktop", "start", "--detach"], check=False, timeout=20)
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        if (status := _docker_status()) is not None:
            return status
        time.sleep(2)
    raise RuntimeError("O Docker Desktop não respondeu. Abra-o, conclua a configuração inicial e tente de novo.")


def _docker_status():
    try:
        result = subprocess.run(["docker", "info", "--format", "{{.OSType}}"],
                                text=True, capture_output=True, timeout=12)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def ensure_docker():
    engine = _start_windows_docker() if os.name == "nt" else _docker_status()
    if engine is None:
        raise RuntimeError("Docker indisponível. Inicie o serviço Docker e confirme que esta conta pode executar docker info.")
    if engine != "linux":
        raise RuntimeError("Use um Docker configurado para executar contêineres Linux.")
    if subprocess.run(["docker", "compose", "version"], capture_output=True).returncode:
        raise RuntimeError("Docker Compose v2 indisponível. Instale o plugin e confirme com docker compose version.")


def prepare_images(compose, directory, env):
    images = subprocess.check_output([*compose, "config", "--images"], cwd=directory, env=env,
                                     text=True).splitlines()
    for image in dict.fromkeys(images):
        if subprocess.run(["docker", "image", "inspect", image], env=env, capture_output=True).returncode:
            print(f"Baixando {image}. Este passo precisa de internet.", flush=True)
            subprocess.run(["docker", "pull", image], env=env, check=True)
