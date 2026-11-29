import socket
import ssl
import sys
from contextlib import closing
from pathlib import Path

import pika

from broker_client import open_connection, publisher


CERTS = Path("/certs")
ROOM = "ta03"
DEVICE_A = "phone_a"
DEVICE_B = "phone_b"
VALIDATOR = "svc-validator"
COORDINATOR = "svc-orchestrator"


def connect(identity, room=ROOM, host="tower-broker", with_certificate=True):
    tls = CERTS / f"{identity}.crt", CERTS / f"{identity}.key"
    return open_connection(host, 5671, room, CERTS / "ca.crt", tls if with_certificate else None)


def refused_connection(identity, **kwargs):
    try:
        with closing(connect(identity, **kwargs)):
            raise AssertionError(f"Conexão indevidamente aceita para {identity} {kwargs}")
    except (pika.exceptions.AMQPConnectionError, ssl.SSLError, OSError):
        pass


def refused_channel(operation):
    try:
        operation()
    except pika.exceptions.ChannelClosedByBroker as error:
        assert error.reply_code == 403, error
    else:
        raise AssertionError("Operação indevidamente autorizada")


def check_access():
    refused_connection("unregistered")
    refused_connection("untrusted")
    refused_connection(DEVICE_A, with_certificate=False)
    refused_connection(DEVICE_A, room="other")
    assert socket.gethostbyname("wrong-san") == socket.gethostbyname("tower-broker")
    refused_connection(DEVICE_A, host="wrong-san")

    for identity in (DEVICE_A, DEVICE_B):
        with closing(connect(identity)) as conn:
            publish = publisher(conn.channel())
            publish(f"tower.ingress.{identity}", "room.command", identity.encode(), identity)

    with closing(connect(DEVICE_A)) as conn:
        publish = publisher(conn.channel())
        refused_channel(lambda: publish("tower.ingress.phone_b", "room.command", b"wrong", "wrong"))
        refused_channel(lambda: conn.channel().basic_get("q.device.ctrl.phone_b"))
        refused_channel(lambda: conn.channel().basic_get("q.device.live.phone_b"))
        refused_channel(lambda: conn.channel().queue_declare("unexpected", durable=True))
        allowed = publisher(conn.channel())
        try:
            allowed("tower.ingress.phone_a", "unrouted", b"unrouted", "unrouted")
        except pika.exceptions.UnroutableError:
            pass
        else:
            raise AssertionError("Publicação sem rota indevidamente confirmada")

    with closing(connect(COORDINATOR)) as conn:
        publish = publisher(conn.channel())
        publish("tower.control.ex", "room.ta03.device.phone_a", b"private", "control-1")

    with closing(connect(DEVICE_A)) as conn:
        channel = conn.channel()
        method, _, body = channel.basic_get("q.device.ctrl.phone_a")
        assert body == b"private"
        channel.basic_ack(method.delivery_tag)

    with closing(connect(DEVICE_B)) as conn:
        assert conn.channel().basic_get("q.device.ctrl.phone_b")[0] is None

    with closing(connect(VALIDATOR)) as conn:
        channel = conn.channel()
        method, properties, body = channel.basic_get("q.ingress.phone_b")
        assert body == b"phone_b" and properties.message_id == DEVICE_B
        channel.basic_ack(method.delivery_tag)

    print("ACL e TLS validados", flush=True)


def receive_first(hold):
    with closing(connect(VALIDATOR)) as conn:
        channel = conn.channel()
        method, properties, body = channel.basic_get("q.ingress.phone_a")
        assert body == b"phone_a" and properties.message_id == DEVICE_A
        assert method.redelivered == (not hold)
        if hold:
            print("UNACKED", flush=True)
            conn.sleep(90)
        else:
            channel.basic_ack(method.delivery_tag)
            assert channel.basic_get("q.ingress.phone_a")[0] is None
            print("Reentrega confirmada, ACK manual e fila vazia", flush=True)


if __name__ == "__main__":
    case = sys.argv[1]
    if case == "access":
        check_access()
    else:
        receive_first(hold=case == "hold")
