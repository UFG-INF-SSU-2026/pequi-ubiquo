"""Gera os instaladores Tower AI a partir da árvore de trabalho."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from downloads import download, extract, sha256
from provision import UV, executable


ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "release"
VERSION = (RELEASE / "versao.txt").read_text(encoding="ascii").strip()
OUTPUT = ROOT / "dados" / "releases" / VERSION
APK = ROOT / "mobile/app/build/outputs/apk/debug/app-debug.apk"
COMPONENTS = {"broker": ("Broker", "broker"), "processamento": ("Processamento", "processador")}
UV_LICENSES = {
    "LICENSE-APACHE": (11357, "c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4"),
    "LICENSE-MIT": (1077, "860e3d7a86b84e6a7012c7a635fc64df475cebc6cce34dfeb73a5982ec58176c"),
}


def stage(component, directory, *, include_uv=True):
    module = ROOT / component
    for pattern in ("*.py", "*.txt", "*.yaml", "*.json", "*.conf", "enabled_plugins", "*.md",
                    "tower_*/**/*.py", "tower_*/**/*.sql"):
        for source in sorted(module.glob(pattern)):
            if source.is_file() and not source.name.endswith(".local.json"):
                relative = source.relative_to(module)
                target = directory / ("MODULO.md" if relative == Path("README.md") else relative)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
    for filename in ("alpha.py", "docker_runtime.py", "downloads.py", "provision.py", "versao.txt", "README.md"):
        shutil.copyfile(RELEASE / filename, directory / filename)
    if include_uv:
        stage_uv(directory)


def stage_uv(directory):
    cache = OUTPUT.parent / "recursos"
    name, size, digest = UV[os.name]
    archive = cache / name
    download(f"https://github.com/astral-sh/uv/releases/download/0.13.10/{name}", archive, size, digest)
    tools = directory / "ferramentas"
    tools.mkdir(exist_ok=True)
    with TemporaryDirectory() as staging:
        extract(archive, Path(staging))
        binary = next(Path(staging).rglob(executable("uv")))
        shutil.copy2(binary, tools / binary.name)
    for filename, (size, digest) in UV_LICENSES.items():
        license_file = cache / f"uv-{filename}"
        download(f"https://raw.githubusercontent.com/astral-sh/uv/0.13.10/{filename}", license_file, size, digest)
        shutil.copyfile(license_file, tools / license_file.name)


def stage_windows(component, command, root):
    stage(component, root)
    if component == "processamento":
        stage("broker", root / "broker", include_uv=False)
        shutil.copyfile(RELEASE / "sala_local.py", root / "sala_local.py")
    (root / "bootstrap-python.cmd").write_text(
        (RELEASE / "bootstrap-python.cmd").read_text(encoding="ascii"), encoding="ascii", newline="\r\n",
    )
    launcher = r"""@echo off
setlocal
if not defined TOWER_ALPHA_DATA set "TOWER_ALPHA_DATA=%LOCALAPPDATA%\TowerAI\dados\@component@"
set "UV_PYTHON_INSTALL_DIR=%TOWER_ALPHA_DATA%\runtime\python"
set "UV_CACHE_DIR=%TOWER_ALPHA_DATA%\runtime\cache"
set "UV_PYTHON_PREFERENCE=only-managed"
set "UV_SYSTEM_CERTS=true"
set "TOWER_PYTHON_ENV=%TOWER_ALPHA_DATA%\runtime\controle"
set "TOWER_PYTHON_VERSION=3.14"
set "TOWER_UV=%~dp0ferramentas\uv.exe"
call "%~dp0bootstrap-python.cmd"
if errorlevel 1 exit /b 1
"%TOWER_PYTHON_ENV%\Scripts\python.exe" -B "%~dp0alpha.py" %*
exit /b %errorlevel%
"""
    (root / f"tower-{command}.cmd").write_text(
        launcher.replace("@component@", component), encoding="ascii", newline="\r\n",
    )


def windows(component, display, command, root, compiler):
    stage_windows(component, command, root)
    subprocess.run([compiler, f"/DTowerComponent={component}", f"/DTowerDisplay={display}",
                    f"/DTowerVersion={VERSION}", f"/DTowerOutput={OUTPUT}",
                    f"/DTowerCommand={command}", f"/DTowerSource={root}", str(RELEASE / "windows.iss")], check=True)


def debian(component, display, command, root):
    stage(component, root / "usr/lib/tower-ai" / component)
    launchers = root / "usr/bin"
    launchers.mkdir(parents=True)
    launcher = launchers / f"tower-{command}"
    script = """#!/bin/sh
set -eu
app="$(dirname -- "$0")/../lib/tower-ai/@component@"
export TOWER_ALPHA_DATA="${TOWER_ALPHA_DATA:-${XDG_DATA_HOME:-$HOME/.local/share}/tower-ai/@component@}"
export UV_PYTHON_INSTALL_DIR="$TOWER_ALPHA_DATA/runtime/python"
export UV_CACHE_DIR="$TOWER_ALPHA_DATA/runtime/cache"
export UV_PYTHON_PREFERENCE=only-managed
export UV_SYSTEM_CERTS=true
runtime="$TOWER_ALPHA_DATA/runtime/controle"
if [ ! -x "$runtime/bin/python" ]; then
    "$app/ferramentas/uv" --no-config venv --allow-existing --python 3.14 "$runtime"
fi
exec "$runtime/bin/python" -B "$app/alpha.py" "$@"
"""
    launcher.write_text(script.replace("@component@", component), encoding="ascii", newline="\n")
    launcher.chmod(0o755)
    metadata = root / "DEBIAN"
    metadata.mkdir()
    docker = "docker.io | docker-ce | docker-desktop, docker-compose-v2 | docker-compose-plugin | docker-desktop"
    libraries = "libgomp1, " if component == "processamento" else ""
    gpu_loader = "Recommends: libvulkan1\n" if component == "processamento" else ""
    (metadata / "control").write_text(
        f"Package: tower-ai-{component}\nVersion: {VERSION.replace('-', '~', 1)}\nArchitecture: amd64\n"
        f"Maintainer: Tower AI\nSection: utils\nPriority: optional\n"
        f"Depends: ca-certificates, {libraries}{docker}\n{gpu_loader}"
        f"Description: Tower AI {display}\n Aplicacao de terminal para a sala local do Tower AI.\n",
        encoding="ascii",
    )
    name = f"tower-ai-{component}-ubuntu-{VERSION}.deb"
    with TemporaryDirectory(prefix=".tower-deb-", dir=OUTPUT) as temporary:
        package = Path(temporary) / name
        subprocess.run(["dpkg-deb", "--root-owner-group", "--build", str(root), str(package)], check=True)
        package.replace(OUTPUT / name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iscc", default=r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe")
    parser.add_argument("--componente", action="append", choices=tuple(COMPONENTS),
                        help="componente a empacotar, repetível. Por padrão, empacota ambos")
    parser.add_argument("--sem-apk", action="store_true", help="empacota apenas os instaladores selecionados")
    args = parser.parse_args()
    if not args.sem_apk and not APK.is_file():
        parser.error("Compile o APK antes de empacotar ou informe --sem-apk.")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    selected = dict.fromkeys(args.componente or COMPONENTS)
    for component in selected:
        display, command = COMPONENTS[component]
        with TemporaryDirectory(prefix="tower-release-") as staging:
            root = Path(staging)
            if os.name == "nt":
                windows(component, display, command, root, args.iscc)
            else:
                debian(component, display, command, root)
    if not args.sem_apk:
        shutil.copyfile(APK, OUTPUT / f"tower-ai-android-{VERSION}.apk")
    shutil.copyfile(RELEASE / "README.md", OUTPUT / "README.md")
    with (OUTPUT / "SHA256SUMS.txt").open("w", encoding="ascii") as checksums:
        for artifact in sorted(OUTPUT.iterdir()):
            if artifact.suffix not in {".exe", ".deb", ".apk"}:
                continue
            checksums.write(f"{sha256(artifact)}  {artifact.name}\n")
            print(artifact)


if __name__ == "__main__":
    main()
