"""Assistente do instalador Windows para uma sala com os dois serviços no PC."""

from contextlib import ExitStack
from ipaddress import IPv4Address
import json
import msvcrt
import os
from pathlib import Path
import re
import shutil
import signal
import socket
import ssl
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.request import ProxyHandler, build_opener
from zipfile import ZipFile

from alpha import BROKER_FILES, CONFIG, DATA, ROOT, stop_child


def lan_addresses():
    command = """
[Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces() |
Where-Object { $_.OperationalStatus -eq 'Up' -and
    $_.NetworkInterfaceType -in @('Ethernet','Wireless80211') } |
ForEach-Object {
    $props = $_.GetIPProperties()
    if ($props.GatewayAddresses.Address.AddressFamily -contains 'InterNetwork') {
        $props.UnicastAddresses |
        Where-Object { $_.Address.AddressFamily -eq 'InterNetwork' } |
        ForEach-Object { $_.Address.IPAddressToString }
    }
}
"""
    output = subprocess.check_output(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
        text=True, timeout=15,
    )
    return list(dict.fromkeys(IPv4Address(line.strip()) for line in output.splitlines() if line.strip()))


def select_address(requested, saved):
    if requested is not None:
        address = requested
    else:
        candidates = lan_addresses()
        private_ranges = ("10.", "192.168.", *(f"172.{part}." for part in range(16, 32)))
        preferred = [ip for ip in candidates if str(ip).startswith(private_ranges)]
        if saved in candidates:
            return saved
        if saved is not None:
            raise ValueError(f"O PC não está mais no endereço configurado ({saved}). "
                             "Conecte-se à rede original. A configuração foi preservada.")
        choices = preferred or candidates
        if len(choices) == 1:
            return choices[0]
        if choices:
            print("Endereços encontrados: " + ", ".join(map(str, choices)), flush=True)
        address = IPv4Address(input("Digite o IPv4 deste PC na rede do celular: ").strip())
    if saved is not None and address != saved:
        raise ValueError(f"A sala está configurada para {saved}. A configuração foi preservada.")
    return address


def prepare_docker():
    if not shutil.which("docker"):
        locations = (
            Path(os.environ["LOCALAPPDATA"]) / "Programs/DockerDesktop/resources/bin",
            Path(os.environ["ProgramFiles"]) / "Docker/Docker/resources/bin",
        )
        for directory in locations:
            if (directory / "docker.exe").is_file():
                os.environ["PATH"] = str(directory) + os.pathsep + os.environ["PATH"]
                break
        else:
            raise ValueError("Docker Desktop não encontrado. Instale-o e abra o atalho novamente.")
    print("Verificando o Docker Desktop. Abra-o se estiver fechado.", flush=True)
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        try:
            result = subprocess.run(["docker", "info", "--format", "{{.OSType}}"], text=True,
                                    capture_output=True, timeout=12)
        except subprocess.TimeoutExpired:
            continue
        if result.returncode == 0:
            if result.stdout.strip() != "linux":
                raise ValueError("No Docker Desktop, selecione o modo de contêineres Linux.")
            break
        time.sleep(2)
    else:
        raise ValueError("O Docker Desktop não respondeu. Abra-o, espere o motor iniciar e abra "
                         "novamente o atalho Tower AI Processamento.")

    for component in ("broker", "processamento"):
        active = subprocess.check_output(["docker", "ps", "-q", "--filter",
                                         f"label=com.docker.compose.project=tower-alpha-{component}"])
        if active.strip():
            raise ValueError("Já existe um serviço Tower AI ativo. Encerre o terminal que o iniciou. "
                             "Se restarem contêineres, pare apenas o grupo Tower AI no Docker Desktop.")
    for image in ("rabbitmq:4.4.1", "postgres:18.7"):
        if subprocess.run(["docker", "image", "inspect", image], stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL).returncode:
            print(f"Baixando {image}. Este passo precisa de internet.", flush=True)
            subprocess.run(["docker", "pull", image], check=True)


def verify_broker_config(broker_config, bundle):
    with ZipFile(bundle) as archive:
        for name in BROKER_FILES:
            path = broker_config / ("." if name == "broker.json" else "certificados") / name
            if not path.is_file() or path.read_bytes() != archive.read(name):
                raise ValueError("A configuração existente do broker não corresponde à do processamento. "
                                 "Verifique a instalação anterior antes de iniciar a sala.")


def check_workers(workers):
    for name, process in workers:
        status = process.poll()
        if status is not None:
            raise RuntimeError(f"{name} encerrou com código {status}. Veja a mensagem acima.")


def wait_for_tls(ip, port, tls, workers):
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        check_workers(workers)
        try:
            with socket.create_connection((str(ip), port), timeout=1) as conn:
                with tls.wrap_socket(conn, server_hostname=str(ip)):
                    return
        except ssl.SSLCertVerificationError as error:
            raise ValueError(f"Certificado inválido em {ip}:{port}: {error.verify_message}") from error
        except OSError:
            time.sleep(0.5)
    raise RuntimeError(f"O serviço em {ip}:{port} não ficou pronto. Veja a mensagem acima.")


def stop_service(process, command, env):
    try:
        if process.poll() is None:
            try:
                process.send_signal(signal.CTRL_BREAK_EVENT)
                process.wait(timeout=8)
            except (OSError, subprocess.TimeoutExpired):
                stop_child(process)
    finally:
        result = subprocess.run([*command, "parar"], env=env, timeout=45)
        if result.returncode:
            print("O Docker não confirmou a parada deste serviço. Confira o grupo Tower AI.", flush=True)


def local_models():
    keys = ("whisper", "qwen", "llama")
    saved = DATA / "modelos.json"
    hints = ROOT / "modelos-locais.json"
    for source in (saved, hints):
        if not source.is_file():
            continue
        settings = json.loads(source.read_bytes())
        paths = tuple(Path(settings[key]) for key in keys)
        if (paths[0] / "model.bin").is_file() and (paths[0] / "tokenizer.json").is_file() and all(
            path.is_file() for path in paths[1:]
        ):
            return paths

    print("Configure os modelos locais uma vez. Cole o caminho completo de cada item.", flush=True)
    paths = tuple(Path(input(prompt).strip().strip('"')).resolve(strict=True) for prompt in (
        "Pasta do Whisper large-v3-turbo (com model.bin): ",
        "Primeiro arquivo GGUF do Qwen2.5-7B-Instruct: ",
        "Executável llama-server.exe: ",
    ))
    if not all((paths[0] / name).is_file() for name in ("model.bin", "tokenizer.json")) or not all(
        path.is_file() for path in paths[1:]
    ):
        raise ValueError("Confira os caminhos dos modelos antes de iniciar a sala.")
    saved.write_text(json.dumps(dict(zip(keys, map(str, paths)))), encoding="utf-8")
    return paths


def start_model_server(qwen, llama, workers, cleanup):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = str(listener.getsockname()[1])
    url = f"http://127.0.0.1:{port}"
    process = subprocess.Popen([
        str(llama), "--model", str(qwen), "--host", "127.0.0.1", "--port", port,
        "--ctx-size", "8192", "--alias", "qwen2.5-7b-instruct", "--threads", "8",
    ], creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    cleanup.callback(stop_child, process)
    workers.append(("Qwen", process))
    http = build_opener(ProxyHandler({}))
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        check_workers(workers)
        try:
            with http.open(url + "/health", timeout=2) as response:
                if json.load(response).get("status") == "ok":
                    return url
        except OSError:
            time.sleep(0.5)
    raise RuntimeError("O Qwen não ficou pronto. Confira o arquivo do modelo e a memória disponível.")


def start_services(address, broker_command, broker_env, processing_command, public_ca, models):
    workers = []
    with ExitStack() as cleanup:
        def start(name, command, env, *options):
            print(f"Iniciando {name}...", flush=True)
            process = subprocess.Popen([*command, "subir", *options], env=env,
                                       creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
            cleanup.callback(stop_service, process, command, env)
            workers.append((name, process))

        admin_tls = ssl.create_default_context(cafile=str(public_ca))
        admin_tls.load_cert_chain(CONFIG / "processing-admin.crt", CONFIG / "processing-admin.key")
        start("RabbitMQ", broker_command, broker_env)
        wait_for_tls(address, 8444, admin_tls, workers)
        ingress_tls = ssl.create_default_context(cafile=str(public_ca))
        options = []
        processing_env = os.environ.copy()
        if models is not None:
            print("Carregando os modelos locais para transcrição e ata...", flush=True)
            whisper, qwen, llama = models
            url = start_model_server(qwen, llama, workers, cleanup)
            ready = Path(cleanup.enter_context(TemporaryDirectory(dir=DATA))) / "whisper-pronto"
            processing_env["TOWER_STT_READY_FILE"] = str(ready)
            options = ["--whisper", str(whisper), "--dispositivo", "cpu", "--qwen", url]
        start("Processamento e PostgreSQL", processing_command, processing_env, *options)
        wait_for_tls(address, 8443, ingress_tls, workers)
        if models is not None:
            deadline = time.monotonic() + 120
            while not ready.is_file():
                check_workers(workers)
                if time.monotonic() >= deadline:
                    raise RuntimeError("O Whisper não ficou pronto. Veja a mensagem acima.")
                time.sleep(0.5)

        def show_code():
            code = subprocess.check_output([*processing_command, "parear"], text=True).strip()
            if not re.fullmatch(r"[0-9]{6}", code):
                raise RuntimeError("O processamento não retornou um código de pareamento.")
            print(f"\nCódigo de pareamento: {code} (vale 5 minutos)", flush=True)

        print(f"\nSala pronta para parear. No Android, use https://{address}:8443", flush=True)
        print(f"Copie este certificado para o Android e importe-o no app: {public_ca}", flush=True)
        print("No app, use Coordenação → Parear → Criar sala → Conectar ao RabbitMQ.", flush=True)
        show_code()
        print("[A] Certificado   [N] Novo código   [T] Atas e PDFs   [S] Parar a sala", flush=True)
        while True:
            check_workers(workers)
            if msvcrt.kbhit():
                key = msvcrt.getwch().lower()
                if key == "a":
                    os.startfile(public_ca.parent)
                elif key == "n":
                    show_code()
                elif key == "t":
                    subprocess.Popen([*processing_command, "atas"], creationflags=subprocess.CREATE_NO_WINDOW)
                elif key == "s":
                    return
            time.sleep(0.25)


def start_local_room(requested, capture_only):
    DATA.mkdir(parents=True, exist_ok=True)
    with (DATA / "sala-local.lock").open("a+b") as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as error:
            raise ValueError("O assistente da sala já está aberto.") from error
        prepare_and_start_room(requested, capture_only)


def prepare_and_start_room(requested, capture_only):
    print("Tower AI · Sala local neste computador", flush=True)
    saved = None
    if CONFIG.is_dir():
        settings = json.loads((CONFIG / "processing.json").read_bytes())
        saved = IPv4Address(settings["processing_ip"])
        if settings["broker_ip"] != str(saved):
            raise ValueError("O processamento já está configurado para um broker em outro PC. "
                             "Use o atalho de terminal no Menu Iniciar para esse modo.")
    address = select_address(requested, saved)
    broker_data = DATA.with_name("broker")
    broker_config = broker_data / "config"
    if saved is None and broker_config.exists():
        raise ValueError("Já há configuração de broker e falta a configuração correspondente no processamento.")
    bundle = CONFIG / "config-broker.zip"
    if broker_config.exists():
        verify_broker_config(broker_config, bundle)

    models = None if capture_only else local_models()
    prepare_docker()
    print(f"Preparando o processamento para o endereço {address}.", flush=True)
    launcher = [sys.executable, "-B", str(ROOT / "alpha.py")]
    requirements = ["--ia"] if models is not None else []
    subprocess.run([*launcher, "preparar", *requirements], check=True)
    interpreter = DATA / "venv/Scripts/python.exe"
    processing_command = [str(interpreter), *launcher[1:]]
    broker_command = [str(interpreter), "-B", str(ROOT / "broker/alpha.py")]
    broker_env = {**os.environ, "TOWER_ALPHA_DATA": str(broker_data)}
    if saved is None:
        subprocess.run([*processing_command, "configurar", "--processamento", str(address),
                        "--broker", str(address)], check=True)
    if not broker_config.exists():
        subprocess.run([*broker_command, "configurar", str(bundle)], env=broker_env, check=True)
    android = DATA / "android"
    android.mkdir(exist_ok=True)
    public_ca = android / "ca.crt"
    shutil.copyfile(CONFIG / "ca.crt", public_ca)
    start_services(address, broker_command, broker_env, processing_command, public_ca, models)
