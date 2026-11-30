import ssl
from pathlib import Path

import pika


def open_connection(host: str, port: int, room: str, ca: Path,
                    certificate: tuple[Path, Path] | None) -> pika.BlockingConnection:
    context = ssl.create_default_context(cafile=str(ca))
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    if certificate is not None:
        context.load_cert_chain(*(str(path) for path in certificate))
    return pika.BlockingConnection(pika.ConnectionParameters(
        host=host,
        port=port,
        virtual_host=room,
        ssl_options=pika.SSLOptions(context, host),
        credentials=pika.credentials.ExternalCredentials(),
        socket_timeout=5,
        stack_timeout=10,
        blocked_connection_timeout=15,
        heartbeat=30,
    ))


def publisher(channel):
    """Return after confirmation; raise on NACK, no route or lost connection."""
    channel.confirm_delivery()

    def publish(exchange: str, routing_key: str, body: bytes, message_id: str, *,
                critical: bool = True, content_type: str = "application/json", headers: dict | None = None):
        channel.basic_publish(
            exchange=exchange,
            routing_key=routing_key,
            body=body,
            properties=pika.BasicProperties(
                delivery_mode=2 if critical else 1, message_id=message_id, content_type=content_type, headers=headers,
            ),
            mandatory=True,
        )

    return publish
