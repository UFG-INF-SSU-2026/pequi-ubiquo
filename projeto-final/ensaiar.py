import argparse
import csv
from datetime import datetime, timezone
from hashlib import file_digest
from ipaddress import IPv4Address
import json
from math import isfinite
import os
from pathlib import Path
import platform
import shutil
import socket
import subprocess
import sys
import time


PROJECT = Path(__file__).resolve().parent
REPO = PROJECT.parent
sys.path.insert(0, str(PROJECT / "processamento" / "tests"))
from ta09_metrics import distribution


HEALTHY_LIMITS_MS = {
    "primeira_parcial": 3000,
    "parcial_continua": 3000,
    "handoff": 2000,
    "broker": 100,
}
TF14 = {
    "LAN estável": "Meça primeira parcial, atualizações seguintes, handoff e trânsito no broker. Registre p95, amostras, relógios e carga.",
    "Wi-Fi": "Interrompa e restaure o Wi-Fi do titular. Confira recuperação, concessão vigente e lacunas.",
    "Broker": "Reinicie somente o RabbitMQ de ensaio com áudio em trânsito. Confira reentrega e titular único.",
    "Processamento": "Reinicie somente o processamento de ensaio com áudio em trânsito. Confira outbox, reconciliação e titular único.",
    "Captação e capacidade": "Compare silêncio normal, falha de captação e telemetria vencida. Registre falsos alertas, fila, CPU, GPU, VRAM e bateria.",
}
TF15 = {
    "AC01": "Valide perfil, pareie a coordenação e ingresse três participantes. Confira TLS, credencial recusada e ação fora do papel.",
    "AC02": "Inicie, pause e retome. Confira que há apenas um titular pronto, que a captação para na pausa e que o texto é preservado.",
    "AC03": "Exercite cancelamento, passagem pela tela e fim da própria fala por tela e voz. Confira devolução ou espera sem titular.",
    "AC04": "Use nome completo, nome incompleto, homônimo, negação e escolha obsoleta. Confira a seleção privada e a autoridade de encerramento.",
    "AC05": "Confira áudio admitido, final curto, revisão de parcial, deduplicação e recuperação. Registre a latência até o APK.",
    "AC06": "Induza silêncio no titular com atividade passiva recente. Compare com controles e confira aviso e segregação dos dados.",
    "AC07": "Encerre e confira cortes, dreno, completude, lacunas e fidelidade à pauta. Salve o PDF pela aplicação local.",
    "AC08": "Reabra após reinício, salve novamente a versão original e publique uma correção. Confira permissões, restauração e descarte controlado.",
    "AC09": "Em uma sessão de ensaio adicional, exercite perda de Wi-Fi, reenvio, falta de ACK, expiração, PAUSE/END e reinícios.",
    "AC10": "Registre latências, erros, filas, CPU, GPU, VRAM e bateria com amostras e inventário. Vincule o ensaio de capacidade.",
    "AC11": "Confirme WAN desligada desde antes do pareamento até salvar e reabrir a ata. Registre como verificou o tráfego LAN.",
}


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def command(args, cwd=REPO):
    return subprocess.run(args, cwd=cwd, text=True, encoding="utf-8", errors="replace",
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30, check=False)


def artifact(path):
    path = path.expanduser().resolve(strict=True)
    with path.open("rb") as stream:
        checksum = file_digest(stream, "sha256").hexdigest()
    return {"arquivo": str(path), "sha256": checksum}


def save(directory, report):
    temporary = directory / "relatorio.tmp"
    temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(directory / "relatorio.json")


def run_bench(args, directory, report):
    suites = [
        ("q0", [sys.executable, "-B", "projeto-final/docs/verificar_acervo.py"], REPO),
        ("processamento", [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-v"],
         PROJECT / "processamento"),
        ("broker", [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-v"],
         PROJECT / "broker"),
    ]
    if args.android:
        gradle = ["cmd.exe", "/d", "/c", "gradlew.bat"] if os.name == "nt" else ["bash", "./gradlew"]
        suites.append(("android", gradle + ["--offline", "assembleDebug", "testDebugUnitTest",
                                              "assembleDebugAndroidTest"], PROJECT / "mobile"))
    report["suite"] = {}
    for label, argv, cwd in suites:
        log = directory / f"{label}.log"
        print(f"Executando {label}. Saída em {log}", flush=True)
        with log.open("w", encoding="utf-8") as stream:
            code = subprocess.run(argv, cwd=cwd, stdout=stream, stderr=subprocess.STDOUT, check=False).returncode
        report["suite"][label] = {"codigo": code, "log": log.name}
        save(directory, report)
    return 1 if any(entry["codigo"] for entry in report["suite"].values()) else 0


def endpoint(value):
    host, _, port = value.rpartition(":")
    try:
        address = IPv4Address(host)
        number = int(port)
        if (address.is_loopback or address.is_unspecified or address.is_multicast
                or address.is_link_local or address.is_reserved or not 1 <= number <= 65535):
            raise ValueError
    except ValueError as error:
        raise argparse.ArgumentTypeError("Informe um IPv4 da LAN e a porta no formato IP:PORTA.") from error
    return str(address), number


def adb(executable, *args):
    result = command([executable, *args])
    if result.returncode:
        raise ValueError(f"ADB retornou erro ao executar {' '.join(args)}")
    return result.stdout.strip()


def inspect_devices(executable, serials, service_ports):
    listing = adb(executable, "devices", "-l")
    ready = {parts[0] for line in listing.splitlines()[1:]
             if len(parts := line.split()) >= 2 and parts[1] == "device"}
    if not set(serials).issubset(ready):
        raise ValueError("O ADB precisa listar os quatro seriais informados no estado device.")
    devices = []
    for index, serial in enumerate(serials):
        qemu = adb(executable, "-s", serial, "shell", "getprop", "ro.kernel.qemu")
        if qemu == "1" or serial.startswith("emulator-"):
            raise ValueError(f"{serial} é um emulador. O modo sala exige quatro celulares físicos.")
        routes = adb(executable, "-s", serial, "reverse", "--list")
        if any(set(line.split()[-2:]) & service_ports for line in routes.splitlines()):
            raise ValueError(f"{serial} tem um ADB reverse nas portas do ensaio. Confira o caminho pela LAN.")
        devices.append({
            "serial": serial,
            "papel": "coordenador" if index == 0 else f"participante {index}",
            "modelo": adb(executable, "-s", serial, "shell", "getprop", "ro.product.model"),
            "android": adb(executable, "-s", serial, "shell", "getprop", "ro.build.version.release"),
            "ipv4": adb(executable, "-s", serial, "shell", "ip", "-4", "-o", "addr", "show", "scope", "global"),
        })
    return devices


def battery(executable, serials):
    snapshot = {}
    for serial in serials:
        try:
            output = adb(executable, "-s", serial, "shell", "dumpsys", "battery")
            snapshot[serial] = {
                key.strip(): value.strip() for line in output.splitlines()
                for key, _, value in [line.partition(":")]
                if key.strip() in ("level", "scale", "temperature", "USB powered", "AC powered")
            }
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            snapshot[serial] = {"erro": str(error)}
    return snapshot


def probe_services(args):
    for address in (args.ingresso, args.broker):
        with socket.create_connection(address, timeout=5):
            print(f"TCP acessível do computador de teste em {address[0]}:{address[1]}")


def record_pdf(case, report):
    evidence = artifact(Path(input("Caminho do PDF original exportado: ").strip()))
    with Path(evidence["arquivo"]).open("rb") as stream:
        if stream.read(5) != b"%PDF-":
            raise ValueError("O arquivo indicado não começa com o cabeçalho PDF.")
    expected = input("SHA-256 original exibido no histórico: ").strip().lower()
    if evidence["sha256"] != expected:
        raise ValueError("O SHA-256 do arquivo diverge do informado pelo operador.")
    if case == "AC08":
        if evidence["sha256"] != report["casos"].get("AC07", {}).get("pdf", {}).get("sha256"):
            raise ValueError("A reexportação precisa ter o mesmo hash registrado no AC07.")
    return evidence


def record_metrics():
    path = Path(input("Caminho do CSV de latências da rodada: ").strip())
    evidence = artifact(path)
    samples = {}
    with Path(evidence["arquivo"]).open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream)
        if not {"condicao", "metrica", "valor_ms"}.issubset(rows.fieldnames or []):
            raise ValueError("O CSV precisa ter as colunas condicao,metrica,valor_ms.")
        for row in rows:
            condition = (row["condicao"] or "").strip()
            metric = (row["metrica"] or "").strip()
            value = float(row["valor_ms"] or "nan")
            if not condition or not metric or not isfinite(value):
                raise ValueError("Cada amostra precisa de condição, métrica e valor finito.")
            samples.setdefault(condition, {}).setdefault(metric, []).append(value)
    evidence["distribuicoes"] = {
        condition: {metric: distribution(values) for metric, values in metrics.items()}
        for condition, metrics in samples.items()
    }
    healthy = evidence["distribuicoes"].get("lan_saudavel", {})
    missing = HEALTHY_LIMITS_MS.keys() - healthy.keys()
    if missing:
        raise ValueError("Métricas ausentes para lan_saudavel: " + ", ".join(sorted(missing)))
    evidence["metas"] = {
        metric: {"limite_ms": limit, "atingida": healthy[metric]["p95"] <= limit}
        for metric, limit in HEALTHY_LIMITS_MS.items()
    }
    return evidence


def guide(cases, args, directory, report):
    for case, instruction in cases.items():
        if case == "AC11":
            probe_services(args)
        print(f"\n{case} · {instruction}")
        began = timestamp()
        choice = input("[a]provado, [r]eprovado, [p]endente ou [q] sair: ").strip().lower()
        while choice not in ("a", "r", "p", "q"):
            choice = input("Digite a, r, p ou q: ").strip().lower()
        if choice == "q":
            return 2
        entry = {"inicio_utc": began, "resultado_observado": input("Observação e referência da evidência: ").strip()}
        entry["estado"] = {"a": "aprovado", "r": "reprovado", "p": "pendente"}[choice]
        if choice != "p":
            try:
                if not entry["resultado_observado"]:
                    raise ValueError("O resultado precisa de uma observação.")
                if choice == "a" and case in ("AC07", "AC08"):
                    entry["pdf"] = record_pdf(case, report)
                if choice == "a" and case in ("LAN estável", "AC10"):
                    entry["metricas"] = record_metrics()
                    if any(not metric["atingida"] for metric in entry["metricas"]["metas"].values()):
                        entry["estado"] = "reprovado"
                if case == "AC11" and choice == "a":
                    confirmed = input("Confirme WAN desligada durante todo o fluxo digitando WAN DESLIGADA: ")
                    if confirmed.strip() != "WAN DESLIGADA":
                        raise ValueError("Faltou confirmar a WAN desligada durante todo o fluxo.")
                    report["wan_desligada_confirmada_no_fim_utc"] = timestamp()
            except (OSError, ValueError) as error:
                entry.update(estado="pendente", erro=str(error))
                print(f"Pendente. {error}")
        entry["fim_utc"] = timestamp()
        report["casos"][case] = entry
        save(directory, report)
    states = {entry["estado"] for entry in report["casos"].values()}
    return 1 if "reprovado" in states else 2 if "pendente" in states else 0


def run_room(args, directory, report):
    if not args.adb:
        raise ValueError("Informe --adb com o caminho do executável ou adicione ADB ao PATH.")
    if len(set(args.serial)) != 4:
        raise ValueError("Informe quatro seriais distintos, com o coordenador primeiro.")
    if args.ingresso[0] == args.broker[0]:
        raise ValueError("Informe os endereços dos dois computadores em IPs distintos.")
    report.update(ingresso=args.ingresso, broker=args.broker, apk=artifact(args.apk),
                  modelos=[artifact(path) for path in args.modelo], casos={})
    ports = {f"tcp:{address[1]}" for address in (args.ingresso, args.broker)}
    report["android"] = inspect_devices(args.adb, args.serial, ports)
    save(directory, report)
    if args.fase == "tf15":
        confirmed = input("Desligue a WAN e mantenha a LAN. Digite WAN DESLIGADA quando confirmar: ").strip()
        if confirmed != "WAN DESLIGADA":
            raise ValueError("A rodada de aceite exige a confirmação inicial da WAN desligada.")
        report["wan_desligada_confirmada_utc"] = timestamp()
        save(directory, report)
    probe_services(args)
    report["bateria_inicio"] = battery(args.adb, args.serial)
    save(directory, report)
    try:
        return guide(TF14 if args.fase == "tf14" else TF15, args, directory, report)
    finally:
        report["bateria_fim"] = battery(args.adb, args.serial)


def main():
    parser = argparse.ArgumentParser(description="Executa regressões em bancada ou guia os ensaios na LAN.")
    parser.add_argument("--saida", type=Path, default=PROJECT / "dados" / "ensaios")
    modes = parser.add_subparsers(dest="ambiente", required=True)
    bench = modes.add_parser("bancada", help="Executa regressões em serviços descartáveis.")
    bench.add_argument("--android", action="store_true", help="Compila e testa o APK com Gradle offline.")
    room = modes.add_parser("sala", help="Guia a execução com os equipamentos físicos.")
    room.add_argument("fase", choices=("tf14", "tf15"))
    room.add_argument("--adb", default=os.environ.get("TOWER_ADB") or shutil.which("adb"))
    room.add_argument("--serial", nargs=4, required=True, metavar="SERIAL")
    room.add_argument("--ingresso", type=endpoint, required=True, metavar="IP:PORTA")
    room.add_argument("--broker", type=endpoint, required=True, metavar="IP:PORTA")
    room.add_argument("--apk", type=Path, required=True)
    room.add_argument("--modelo", type=Path, action="append", default=[])
    args = parser.parse_args()

    directory = args.saida.resolve() / f"{args.ambiente}-{time.time_ns()}"
    directory.mkdir(parents=True)
    revision = command(["git", "rev-parse", "HEAD"])
    status = command(["git", "status", "--porcelain"])
    report = {"ambiente": args.ambiente, "fase": getattr(args, "fase", None),
              "inicio_utc": timestamp(), "host": platform.node(), "sistema": platform.platform(),
              "revisao": revision.stdout.strip() if revision.returncode == 0 else None,
              "alteracoes_locais": bool(status.stdout.strip()) if status.returncode == 0 else None}
    try:
        code = run_bench(args, directory, report) if args.ambiente == "bancada" else run_room(args, directory, report)
    except (OSError, ValueError, subprocess.TimeoutExpired, EOFError, KeyboardInterrupt) as error:
        report["interrupcao"] = str(error) or type(error).__name__
        print(f"Execução interrompida. {report['interrupcao']}", file=sys.stderr)
        code = 2
    report.update(fim_utc=timestamp(), codigo=code)
    save(directory, report)
    print(f"Relatório em {directory / 'relatorio.json'}")
    return code


if __name__ == "__main__":
    sys.exit(main())
