CREATE TABLE pairing_code (
    singleton boolean PRIMARY KEY CHECK (singleton),
    code_digest bytea NOT NULL,
    expires_at timestamptz NOT NULL,
    failures integer NOT NULL DEFAULT 0 CHECK (failures >= 0),
    consumed_at timestamptz
);

CREATE TABLE paired_coordinators (
    coordinator_id text PRIMARY KEY,
    certificate_fingerprint text NOT NULL UNIQUE,
    key_fingerprint text NOT NULL,
    given_name text NOT NULL,
    family_name text NOT NULL,
    expires_at timestamptz NOT NULL,
    revoked_at timestamptz,
    room_id text UNIQUE REFERENCES rooms
);

CREATE TABLE room_ingress (
    room_id text PRIMARY KEY REFERENCES rooms,
    title text,
    join_expires_at timestamptz NOT NULL
);

CREATE TABLE ingress_enrollments (
    room_id text NOT NULL,
    device_id text PRIMARY KEY,
    key_fingerprint text NOT NULL,
    request_id text NOT NULL,
    request_fingerprint text NOT NULL,
    certificate_pem text NOT NULL,
    expires_at timestamptz NOT NULL,
    capture_notice_at timestamptz,
    broker_revoked_at timestamptz,
    UNIQUE (room_id, key_fingerprint),
    UNIQUE (room_id, request_id),
    FOREIGN KEY (room_id, device_id) REFERENCES devices (room_id, device_id)
);
