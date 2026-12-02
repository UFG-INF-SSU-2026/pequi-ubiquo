ALTER TABLE sensor_rooms ADD COLUMN multichannel boolean NOT NULL DEFAULT false,
    ADD COLUMN capture_block_samples integer NOT NULL DEFAULT 96000
    CHECK (capture_block_samples BETWEEN 16000 AND 96000);

CREATE TABLE capture_periods (
    room_id text NOT NULL REFERENCES rooms,
    version bigint NOT NULL,
    started_at timestamptz NOT NULL,
    ended_at timestamptz,
    PRIMARY KEY (room_id, version)
);

CREATE TABLE multichannel_chunks (
    room_id text NOT NULL,
    period bigint NOT NULL,
    device_id text NOT NULL,
    stream_id text NOT NULL,
    seq bigint NOT NULL CHECK (seq >= 0),
    captured_at timestamptz NOT NULL,
    capture_end timestamptz NOT NULL,
    received_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    is_last boolean NOT NULL,
    digest text NOT NULL,
    pcm bytea NOT NULL CHECK (octet_length(pcm) <= 192000 AND octet_length(pcm) % 2 = 0),
    PRIMARY KEY (room_id, period, device_id, stream_id, seq),
    FOREIGN KEY (room_id, period) REFERENCES capture_periods,
    FOREIGN KEY (room_id, device_id) REFERENCES devices (room_id, device_id)
);

CREATE TABLE multichannel_transcripts (
    snapshot_id text PRIMARY KEY REFERENCES transcript_snapshots,
    result jsonb NOT NULL
);
