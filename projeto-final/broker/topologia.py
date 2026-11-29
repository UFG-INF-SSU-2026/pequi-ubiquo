import argparse
import json
import re


INGRESS_KEYS = ("audio.frame", "room.command", "device.ack")
EPHEMERAL_KEYS = ("sensing.ambient", "device.heartbeat")

# Each service can only read its inputs and publish to its outputs.
SERVICES = {
    "validator": (("tower.audio.ex", "tower.telemetry.ex", "tower.lifecycle.ex"), ()),
    "orchestrator": (
        ("tower.control.ex", "tower.intent.ex", "tower.live.ex", "tower.minutes.ex"),
        ("q.room.commands", "q.room.heartbeats", "q.stt.results", "q.stt.partials",
         "q.intent.results", "q.minutes.results", "q.sensing.telemetry"),
    ),
    "stt": (("tower.stt.ex",), ("q.audio.chunks",)),
    "intent": (("tower.intent.results.ex",), ("q.intent.requests",)),
    "minutes": (("tower.minutes.results.ex",), ("q.minutes.generate",)),
    "operator": ((), ("q.dead.letter",)),
}


def _pattern(resources):
    if not resources:
        return "^$"
    return "^(?:" + "|".join(re.escape(resource) for resource in resources) + ")$"


def definitions(room: str, devices: list[str]) -> dict:
    if not devices or len(devices) != len(set(devices)):
        raise ValueError("Informe dispositivos distintos")
    if any(not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", value) for value in [room, *devices]):
        raise ValueError("IDs devem ter de 1 a 64 letras ASCII, dígitos, hífens ou sublinhados")

    result = {kind: [] for kind in ("vhosts", "users", "permissions", "exchanges", "queues", "bindings")}
    result["vhosts"].append({"name": room})

    def grant(identity, writes, reads):
        result["users"].append({"name": identity, "password_hash": "", "tags": []})
        result["permissions"].append({
            "user": identity, "vhost": room, "configure": "^$",
            "write": _pattern(writes), "read": _pattern(reads),
        })

    def queue(name, exchange, keys, ttl=None, dead_letter=True, limit=2048):
        arguments = {
            "x-queue-type": "classic", "x-max-length": limit,
            "x-max-length-bytes": 64 * 1024 * 1024,
            "x-overflow": "reject-publish",
        }
        if ttl is not None:
            arguments.update({"x-message-ttl": ttl, "x-overflow": "drop-head"})
        elif dead_letter:
            arguments["x-dead-letter-exchange"] = "tower.dlx"
        result["queues"].append({
            "name": name, "vhost": room, "durable": True, "auto_delete": False, "arguments": arguments,
        })
        for key in keys:
            result["bindings"].append({
                "source": exchange, "vhost": room, "destination": name, "destination_type": "queue",
                "routing_key": key, "arguments": {},
            })

    def exchange(name, kind="direct"):
        result["exchanges"].append({
            "name": name, "vhost": room, "type": kind, "durable": True,
            "auto_delete": False, "internal": False, "arguments": {},
        })

    for name in ("audio", "telemetry", "lifecycle", "intent", "intent.results", "minutes", "minutes.results"):
        exchange(f"tower.{name}.ex")
    for name in ("control", "stt", "live"):
        exchange(f"tower.{name}.ex", "topic")
    exchange("tower.dlx", "fanout")

    queue("q.dead.letter", "tower.dlx", ("",), dead_letter=False)
    queue("q.audio.chunks", "tower.audio.ex", ("audio.frame",))
    queue("q.sensing.telemetry", "tower.telemetry.ex", ("sensing.ambient",), ttl=5000, limit=256)
    queue("q.room.commands", "tower.lifecycle.ex", ("room.command", "device.ack"))
    queue("q.room.heartbeats", "tower.lifecycle.ex", ("device.heartbeat",), ttl=30000, limit=256)
    queue("q.stt.results", "tower.stt.ex", ("transcript.final", "stt.drained"))
    queue("q.stt.partials", "tower.stt.ex", ("transcript.partial",), ttl=15000, limit=256)
    queue("q.intent.requests", "tower.intent.ex", ("intent.classify",))
    queue("q.intent.results", "tower.intent.results.ex", ("intent.detected",))
    queue("q.minutes.generate", "tower.minutes.ex", ("minutes.build",))
    queue("q.minutes.results", "tower.minutes.results.ex", ("minutes.completed", "minutes.failed"))

    ingress_queues = []
    for device in sorted(devices):
        ingress = f"tower.ingress.{device}"
        critical = f"q.ingress.{device}"
        ephemeral = f"q.ingress.ephemeral.{device}"
        control = f"q.device.ctrl.{device}"
        live = f"q.device.live.{device}"
        exchange(ingress)
        queue(critical, ingress, INGRESS_KEYS)
        queue(ephemeral, ingress, EPHEMERAL_KEYS, ttl=5000, limit=256)
        queue(control, "tower.control.ex", (f"room.{room}.device.{device}", f"room.{room}.all"))
        queue(live, "tower.live.ex", (f"room.{room}.transcript",), ttl=15000, limit=256)
        grant(f"tower-device-{device}", (ingress,), (control, live))
        ingress_queues.extend((critical, ephemeral))

    for service, (writes, reads) in SERVICES.items():
        grant(f"tower-svc-{service}", writes, ingress_queues if service == "validator" else reads)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gera as definições RabbitMQ de uma sala para importação local")
    parser.add_argument("room")
    parser.add_argument("devices", nargs="+")
    args = parser.parse_args()
    try:
        print(json.dumps(definitions(args.room, args.devices), indent=2))
    except ValueError as error:
        parser.error(str(error))
