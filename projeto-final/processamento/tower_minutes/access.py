from hashlib import sha256
import hmac
import re


def history_key(secret, room):
    signature = hmac.new(secret, f"minutes-history:{room}".encode(), sha256).hexdigest()[:32]
    return f"{room}.{signature}"


def history_room(secret, value):
    value = value.strip()
    if not re.fullmatch(r"[0-9a-f]{32}\.[0-9a-f]{32}", value):
        raise ValueError("Chave de histórico inválida")
    room = value.split(".")[0]
    if not hmac.compare_digest(history_key(secret, room), value):
        raise ValueError("Chave de histórico inválida")
    return room
