"""Gera os instaladores Tower AI a partir da árvore de trabalho."""

import argparse
from hashlib import file_digest
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "release"
VERSION = "0.2.0-alpha.2"
OUTPUT = ROOT / "dados" / "releases" / VERSION
APK = ROOT / "mobile/app/build/outputs/apk/debug/app-debug.apk"
COMPONENTS = {"broker": ("Broker", "broker"), "processamento": ("Processamento", "processador")}


def stage(component, directory):
    module = ROOT / component
    for pattern in ("*.py", "*.txt", "*.yaml", "*.json", "*.conf", "enabled_plugins", "README.md",
                    "tower_*/**/*.py", "tower_*/**/*.sql"):
        for source in sorted(module.glob(pattern)):
            if source.is_file() and not source.name.endswith(".local.json"):
                relative = source.relative_to(module)
                target = directory / ("MODULO.md" if relative == Path("README.md") else relative)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
    shutil.copyfile(RELEASE / "alpha.py", directory / "alpha.py")
    shutil.copyfile(RELEASE / "README.md", directory / "README.md")


def windows(component, display, command, root, compiler, local_models=None):
    stage(component, root)
    if component == "processamento":
        stage("broker", root / "broker")
        shutil.copyfile(RELEASE / "sala_local.py", root / "sala_local.py")
        if local_models is not None:
            shutil.copyfile(local_models, root / "modelos-locais.json")
    (root / f"tower-{command}.cmd").write_text(r"""@echo off
setlocal
if not defined TOWER_ALPHA_DATA set "TOWER_ALPHA_DATA=%LOCALAPPDATA%\TowerAI\dados\@component@"
if exist "%TOWER_ALPHA_DATA%\venv\Scripts\python.exe" (
    "%TOWER_ALPHA_DATA%\venv\Scripts\python.exe" -B "%~dp0alpha.py" %*
) else (
    where py >nul 2>nul
    if errorlevel 1 (
        python -B "%~dp0alpha.py" %*
    ) else (
        py -3.14 -B "%~dp0alpha.py" %*
    )
)
exit /b %errorlevel%
""".replace("@component@", component), encoding="ascii", newline="\r\n")
    subprocess.run([compiler, f"/DTowerComponent={component}", f"/DTowerDisplay={display}",
                    f"/DTowerVersion={VERSION}", f"/DTowerOutput={OUTPUT}",
                    f"/DTowerCommand={command}", f"/DTowerSource={root}", str(RELEASE / "windows.iss")], check=True)


def debian(component, display, command, root):
    stage(component, root / "usr/lib/tower-ai" / component)
    launchers = root / "usr/bin"
    launchers.mkdir(parents=True)
    launcher = launchers / f"tower-{command}"
    launcher.write_text("""#!/bin/sh
set -eu
app="$(dirname -- "$0")/../lib/tower-ai/@component@"
export TOWER_ALPHA_DATA="${TOWER_ALPHA_DATA:-${XDG_DATA_HOME:-$HOME/.local/share}/tower-ai/@component@}"
if [ -x "$TOWER_ALPHA_DATA/venv/bin/python" ]; then
    exec "$TOWER_ALPHA_DATA/venv/bin/python" -B "$app/alpha.py" "$@"
fi
exec python3 -B "$app/alpha.py" "$@"
""".replace("@component@", component), encoding="ascii", newline="\n")
    launcher.chmod(0o755)
    metadata = root / "DEBIAN"
    metadata.mkdir()
    depends = "python3 (>= 3.14), python3-venv" if component == "processamento" else "python3"
    (metadata / "control").write_text(
        f"Package: tower-ai-{component}\nVersion: {VERSION.replace('-', '~', 1)}\nArchitecture: all\n"
        f"Maintainer: Tower AI\nSection: utils\nPriority: optional\nDepends: {depends}\n"
        f"Suggests: docker.io | docker-ce, docker-compose-v2 | docker-compose-plugin\n"
        f"Description: Tower AI {display} alpha\n Aplicacao de terminal para a sala local do Tower AI.\n",
        encoding="ascii",
    )
    subprocess.run(["dpkg-deb", "--root-owner-group", "--build", str(root),
                    str(OUTPUT / f"tower-ai-{component}-ubuntu-{VERSION}.deb")], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iscc", default=r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe")
    parser.add_argument("--modelos-locais", type=Path, help="caminhos dos modelos já instalados no PC de destino")
    parser.add_argument("--componente", action="append", choices=tuple(COMPONENTS),
                        help="componente a empacotar, repetível. Por padrão, empacota ambos")
    parser.add_argument("--sem-apk", action="store_true", help="empacota apenas os instaladores selecionados")
    args = parser.parse_args()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    selected = dict.fromkeys(args.componente or COMPONENTS)
    for component in selected:
        display, command = COMPONENTS[component]
        with TemporaryDirectory(prefix="tower-release-") as staging:
            root = Path(staging)
            if os.name == "nt":
                windows(component, display, command, root, args.iscc, args.modelos_locais)
            else:
                debian(component, display, command, root)
    if not args.sem_apk and APK.is_file():
        shutil.copyfile(APK, OUTPUT / f"tower-ai-android-{VERSION}.apk")
    shutil.copyfile(RELEASE / "README.md", OUTPUT / "README.md")
    with (OUTPUT / "SHA256SUMS.txt").open("w", encoding="ascii") as checksums:
        for artifact in sorted(OUTPUT.iterdir()):
            if artifact.suffix not in {".exe", ".deb", ".apk"}:
                continue
            with artifact.open("rb") as stream:
                checksum = file_digest(stream, "sha256").hexdigest()
            checksums.write(f"{checksum}  {artifact.name}\n")
            print(artifact)


if __name__ == "__main__":
    main()
