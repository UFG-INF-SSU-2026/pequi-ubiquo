CREATE TABLE room_presence (
    room_id text NOT NULL,
    device_id text NOT NULL,
    session_id text NOT NULL,
    nonce text NOT NULL,
    available boolean NOT NULL,
    seen_at timestamptz NOT NULL,
    PRIMARY KEY (room_id, device_id),
    FOREIGN KEY (room_id, device_id) REFERENCES devices (room_id, device_id)
);

ALTER TABLE rooms ADD COLUMN pending_device_id text;
ALTER TABLE rooms ADD COLUMN pending_session_id text;
ALTER TABLE rooms ADD FOREIGN KEY (room_id, pending_device_id) REFERENCES devices (room_id, device_id);
ALTER TABLE rooms ADD CHECK ((pending_device_id IS NULL) = (pending_session_id IS NULL));

ALTER TABLE speaking_turns ADD COLUMN session_id text;
ALTER TABLE speaking_turns ADD COLUMN grant_message_id text;
ALTER TABLE speaking_turns ADD COLUMN revoke_message_id text;
ALTER TABLE speaking_turns ADD COLUMN durable_through bigint CHECK (durable_through >= -1);
