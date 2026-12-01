ALTER TABLE participants ALTER COLUMN given_name DROP NOT NULL;
ALTER TABLE participants ALTER COLUMN family_name DROP NOT NULL;
ALTER TABLE participants ALTER COLUMN normalized_name DROP NOT NULL;
ALTER TABLE participants ADD CHECK (
    num_nonnulls(given_name, family_name, normalized_name) IN (0, 3)
);

ALTER TABLE paired_coordinators ALTER COLUMN given_name DROP NOT NULL;
ALTER TABLE paired_coordinators ALTER COLUMN family_name DROP NOT NULL;
ALTER TABLE paired_coordinators ADD CHECK (num_nonnulls(given_name, family_name) IN (0, 2));

CREATE TABLE sensor_rooms (
    room_id text PRIMARY KEY REFERENCES rooms,
    host_device_id text NOT NULL,
    join_code text UNIQUE CHECK (join_code ~ '^[0-9]{6}$'),
    duration_seconds integer CHECK (duration_seconds > 0),
    active_elapsed_ms bigint NOT NULL DEFAULT 0 CHECK (active_elapsed_ms >= 0),
    active_since timestamptz,
    last_source_change_at timestamptz,
    FOREIGN KEY (room_id, host_device_id) REFERENCES devices (room_id, device_id)
);

ALTER TABLE room_finalizations DROP CONSTRAINT room_finalizations_ended_by_check;
ALTER TABLE room_finalizations ADD CHECK (ended_by IN ('MANUAL', 'TIMER', 'VERBAL_COMMAND_CONFIRMED', 'LEGACY'));
