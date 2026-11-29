CREATE TABLE rooms (
    room_id text PRIMARY KEY,
    coordinator_participant_id text NOT NULL,
    state text NOT NULL DEFAULT 'WAITING'
        CHECK (state IN ('WAITING', 'ACTIVE', 'PAUSED', 'RECOVERING', 'FINALIZING', 'FINALIZATION_FAILED', 'CLOSED')),
    room_version bigint NOT NULL DEFAULT 0 CHECK (room_version >= 0),
    current_turn_id text,
    complete boolean,
    created_at timestamptz NOT NULL DEFAULT now(),
    ended_at timestamptz
);

CREATE TABLE participants (
    participant_id text PRIMARY KEY,
    room_id text NOT NULL REFERENCES rooms,
    given_name text NOT NULL CHECK (given_name ~ '[^[:space:]]'),
    family_name text NOT NULL CHECK (family_name ~ '[^[:space:]]'),
    full_name text GENERATED ALWAYS AS (given_name || ' ' || family_name) STORED,
    normalized_name text NOT NULL CHECK (normalized_name <> ''),
    UNIQUE (room_id, participant_id)
);
CREATE INDEX participant_name ON participants (room_id, normalized_name);
ALTER TABLE rooms ADD FOREIGN KEY (room_id, coordinator_participant_id)
    REFERENCES participants (room_id, participant_id) DEFERRABLE INITIALLY DEFERRED;

CREATE TABLE devices (
    device_id text PRIMARY KEY,
    room_id text NOT NULL,
    participant_id text NOT NULL,
    authorized_at timestamptz NOT NULL DEFAULT now(),
    revoked_at timestamptz,
    UNIQUE (room_id, device_id),
    FOREIGN KEY (room_id, participant_id) REFERENCES participants (room_id, participant_id)
);

CREATE TABLE client_certificates (
    issuer_fingerprint text NOT NULL CHECK (issuer_fingerprint ~ '^[0-9a-f]{64}$'),
    serial text NOT NULL,
    device_id text NOT NULL REFERENCES devices,
    fingerprint text NOT NULL UNIQUE CHECK (fingerprint ~ '^[0-9a-f]{64}$'),
    valid_from timestamptz NOT NULL,
    valid_until timestamptz NOT NULL CHECK (valid_until > valid_from),
    revoked_at timestamptz,
    PRIMARY KEY (issuer_fingerprint, serial)
);
CREATE INDEX certificates_by_device ON client_certificates (device_id);
