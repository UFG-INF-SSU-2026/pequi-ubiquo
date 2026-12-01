from .storage import DRAIN_ROUTE, EXCHANGE, FINAL_ROUTE, LIVE_EXCHANGE, PARTIAL_ROUTE, live_route, segment


def relay(store, room, route, payload, publish_partial):
    if (not isinstance(payload, dict) or payload.get("room_id") != room or payload.get("schema_version") != 2
            or not isinstance(payload.get("message_id"), str) or not isinstance(payload.get("turn_id"), str)
            or type(payload.get("token_version")) is not int):
        return False

    def author(conn):
        return conn.execute(
            """SELECT COALESCE(p.full_name, 'Captação') FROM speaking_turns t
               JOIN devices d ON (d.room_id,d.device_id)=(t.room_id,t.device_id)
               JOIN participants p ON (p.room_id,p.participant_id)=(d.room_id,d.participant_id)
               WHERE t.room_id=%s AND t.turn_id=%s AND t.token_version=%s""",
            (room, payload["turn_id"], payload["token_version"]),
        ).fetchone()

    if route == PARTIAL_ROUTE:
        if not valid_partial(payload):
            return False
        with store.connection() as conn:
            speaker = author(conn)
        if speaker is None:
            return False
        publish_partial({**payload, "speaker": speaker[0]})
        return True

    if route not in {FINAL_ROUTE, DRAIN_ROUTE}:
        return False

    def persist(tx):
        speaker = author(tx.conn)
        if speaker is None:
            return False
        identifier = payload["message_id"]
        if route == FINAL_ROUTE:
            key = payload.get("segment_id")
            if not isinstance(key, str):
                return False
            final = tx.conn.execute(
                """SELECT start_offset,end_offset,text_final,revision,final_sequence FROM transcript_segments
                   WHERE turn_id=%s AND segment_id=%s""", (payload["turn_id"], key),
            ).fetchone()
            if final is None:
                return False
            start, end, text, revision, seq = final
            result = {**payload, **segment(start, end, text, revision, key, status="FINAL",
                                           final_sequence=seq, speaker=speaker[0])}
        else:
            committed = tx.conn.execute(
                """SELECT o.payload FROM outbox o JOIN stt_progress s ON s.turn_id=%s
                   WHERE o.room_id=%s AND o.event_id=%s AND o.exchange=%s AND o.routing_key=%s
                     AND s.drained_at IS NOT NULL""",
                (payload["turn_id"], room, identifier, EXCHANGE, DRAIN_ROUTE),
            ).fetchone()
            if committed != (payload,):
                return False
            tx.conn.execute(
                """UPDATE stt_progress SET drain_received_at=COALESCE(drain_received_at,clock_timestamp())
                   WHERE turn_id=%s""", (payload["turn_id"],),
            )
            result = {**payload, "command": "STT_DRAINED"}
        tx.enqueue(f"live-{identifier}", LIVE_EXCHANGE, live_route(room),
                   {**result, "message_id": f"live-{identifier}"})
        return True

    new, result = store.apply_once(room, "stt-relay", payload["message_id"], persist)
    return not new or result


def valid_partial(payload):
    numbers = ("revision", "start_ms", "end_ms", "source_end_ms")
    return (payload.get("status") == "PARTIAL" and isinstance(payload.get("segment_id"), str)
            and isinstance(payload.get("text"), str)
            and all(type(payload.get(key)) is int and payload[key] >= 0 for key in numbers)
            and payload["start_ms"] <= payload["end_ms"] <= payload["source_end_ms"])
