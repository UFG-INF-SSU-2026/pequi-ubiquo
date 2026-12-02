from datetime import datetime

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb


def load_or_process(repository, snapshot):
    from .pipeline import process

    room, identity = snapshot["room_id"], snapshot["snapshot_id"]
    with psycopg.connect(repository.store.dsn, autocommit=True) as conn:
        cached = conn.execute("SELECT result FROM multichannel_transcripts WHERE snapshot_id=%s", (identity,)).fetchone()
        if cached:
            return cached[0]
        periods = {version: (start, end) for version, start, end in conn.execute(
            "SELECT version,started_at,ended_at FROM capture_periods WHERE room_id=%s ORDER BY version", (room,),
        )}
        with conn.cursor(row_factory=dict_row) as cursor:
            chunks = cursor.execute(
                """SELECT period,device_id,stream_id,seq,captured_at,capture_end,received_at,is_last,
                          octet_length(pcm)/2 AS samples, capture_block_samples AS block_samples
                   FROM multichannel_chunks JOIN sensor_rooms USING (room_id) WHERE room_id=%s ORDER BY device_id,period,stream_id,seq""", (room,),
            ).fetchall()

        def pcm(row):
            return conn.execute(
                """SELECT pcm FROM multichannel_chunks WHERE
                   (room_id,period,device_id,stream_id,seq)=(%s,%s,%s,%s,%s)""",
                (room, row["period"], row["device_id"], row["stream_id"], row["seq"]),
            ).fetchone()[0]

        result = process(datetime.fromisoformat(snapshot["metadata"]["started_at"]), periods, chunks, pcm)
    with repository.store.connection() as conn:
        conn.execute("SELECT 1 FROM rooms WHERE room_id=%s FOR UPDATE", (room,))
        if repository._active(conn, snapshot) == ("PENDING",):
            complete = is_complete(result)
            conn.execute("INSERT INTO multichannel_transcripts (snapshot_id,result) VALUES (%s,%s) "
                         "ON CONFLICT (snapshot_id) DO NOTHING", (identity, Jsonb(result)))
            conn.execute(
                """UPDATE transcript_snapshots SET complete=%s,
                          metadata=metadata || jsonb_build_object('net_audio_ms', %s::integer)
                   WHERE snapshot_id=%s""", (complete, result.get("net_audio_ms", 0), identity),
            )
            conn.execute("UPDATE minutes_versions SET complete=%s WHERE snapshot_id=%s AND version=%s",
                         (complete, identity, snapshot["version"]))
        return result


def is_complete(result):
    incomplete = {"NO_AUDIO", "NO_CHANNEL", "MONO_FALLBACK", "GSS_ERROR"}
    return not any(item["code"] in incomplete for item in result["warnings"])


def apply_transcript(snapshot, result):
    snapshot["complete"] = is_complete(result)
    snapshot["metadata"]["acoustic_warnings"] = result["warnings"]
    snapshot["metadata"]["net_audio_ms"] = result.get("net_audio_ms", 0)
    snapshot["segments"] = [
        {**item, "evidence": f"E{index:04d}", "turn": item["speaker_id"], "speaker": item["speaker_id"]}
        for index, item in enumerate(result["segments"], 1)
    ]
