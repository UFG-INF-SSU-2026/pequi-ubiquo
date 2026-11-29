CREATE TABLE speaking_turns (
    turn_id text PRIMARY KEY,
    room_id text NOT NULL,
    device_id text NOT NULL,
    token_version bigint NOT NULL CHECK (token_version >= 0),
    phase text NOT NULL CHECK (phase IN ('OFFERED', 'CURRENT', 'REVOKING', 'DRAINING', 'CLOSED')),
    lease_deadline timestamptz NOT NULL,
    cut_seq bigint CHECK (cut_seq >= -1),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (room_id, turn_id),
    UNIQUE (room_id, token_version),
    FOREIGN KEY (room_id, device_id) REFERENCES devices (room_id, device_id)
);
CREATE UNIQUE INDEX one_live_turn_per_room ON speaking_turns (room_id)
    WHERE phase IN ('OFFERED', 'CURRENT', 'REVOKING');
ALTER TABLE rooms ADD FOREIGN KEY (room_id, current_turn_id)
    REFERENCES speaking_turns (room_id, turn_id);

CREATE TABLE audio_frames (
    turn_id text NOT NULL REFERENCES speaking_turns,
    chunk_seq bigint NOT NULL CHECK (chunk_seq >= 0),
    sample_offset bigint NOT NULL CHECK (sample_offset >= 0),
    byte_size integer NOT NULL CHECK (byte_size > 0 AND byte_size % 2 = 0),
    sha256 text NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    pcm bytea CHECK (octet_length(pcm) = byte_size),
    admitted_at timestamptz NOT NULL DEFAULT now(),
    purged_at timestamptz,
    CHECK ((pcm IS NULL) = (purged_at IS NOT NULL)),
    PRIMARY KEY (turn_id, chunk_seq)
);

CREATE TABLE capture_gaps (
    turn_id text NOT NULL REFERENCES speaking_turns,
    first_seq bigint NOT NULL CHECK (first_seq >= 0),
    last_seq bigint NOT NULL CHECK (last_seq >= first_seq),
    first_offset bigint CHECK (first_offset >= 0),
    end_offset bigint CHECK (end_offset > first_offset),
    cause text NOT NULL,
    disposition text NOT NULL DEFAULT 'PENDING'
        CHECK (disposition IN ('PENDING', 'RECOVERED', 'ACCEPTED')),
    PRIMARY KEY (turn_id, first_seq)
);

CREATE TABLE transcript_segments (
    turn_id text NOT NULL REFERENCES speaking_turns,
    segment_id text NOT NULL,
    start_offset bigint NOT NULL CHECK (start_offset >= 0),
    end_offset bigint NOT NULL CHECK (end_offset > start_offset),
    text_final text NOT NULL,
    revision integer NOT NULL CHECK (revision >= 0),
    PRIMARY KEY (turn_id, segment_id)
);
