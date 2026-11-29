CREATE TABLE transcript_snapshots (
    snapshot_id text PRIMARY KEY,
    room_id text NOT NULL REFERENCES rooms,
    complete boolean NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (room_id, snapshot_id)
);

CREATE TABLE snapshot_segments (
    room_id text NOT NULL,
    snapshot_id text NOT NULL,
    position integer NOT NULL CHECK (position >= 0),
    turn_id text NOT NULL,
    segment_id text NOT NULL,
    PRIMARY KEY (snapshot_id, position),
    UNIQUE (snapshot_id, turn_id, segment_id),
    FOREIGN KEY (room_id, snapshot_id) REFERENCES transcript_snapshots (room_id, snapshot_id),
    FOREIGN KEY (room_id, turn_id) REFERENCES speaking_turns (room_id, turn_id),
    FOREIGN KEY (turn_id, segment_id) REFERENCES transcript_segments
);

CREATE TABLE minutes_versions (
    snapshot_id text NOT NULL REFERENCES transcript_snapshots,
    version integer NOT NULL CHECK (version > 0),
    status text NOT NULL CHECK (status IN ('PENDING', 'READY', 'FAILED')),
    complete boolean NOT NULL,
    document jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (snapshot_id, version)
);

CREATE TABLE pdf_artifacts (
    snapshot_id text NOT NULL,
    version integer NOT NULL,
    local_path text NOT NULL CHECK (local_path <> ''),
    sha256 text NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (snapshot_id, version),
    FOREIGN KEY (snapshot_id, version) REFERENCES minutes_versions
);

CREATE TABLE inbox (
    consumer text NOT NULL,
    message_id text NOT NULL,
    room_id text NOT NULL REFERENCES rooms,
    processed_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer, message_id)
);

CREATE TABLE outbox (
    sequence bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id text NOT NULL UNIQUE CHECK (event_id <> ''),
    room_id text NOT NULL REFERENCES rooms,
    exchange text NOT NULL CHECK (exchange <> ''),
    routing_key text NOT NULL CHECK (routing_key <> ''),
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    attempts integer NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    next_attempt_at timestamptz NOT NULL DEFAULT now(),
    published_at timestamptz
);
CREATE INDEX outbox_pending_room ON outbox (room_id, sequence) WHERE published_at IS NULL;
CREATE INDEX outbox_pending_retry ON outbox (next_attempt_at, sequence) WHERE published_at IS NULL;
