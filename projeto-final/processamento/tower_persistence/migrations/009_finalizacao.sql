ALTER TABLE stt_progress ADD COLUMN drain_received_at timestamptz;

UPDATE stt_progress s SET drain_received_at = s.drained_at
WHERE s.drained_at IS NOT NULL AND EXISTS (
    SELECT 1 FROM outbox o JOIN inbox i ON i.message_id=o.event_id AND i.room_id=o.room_id
    WHERE i.consumer='stt-relay' AND o.exchange='tower.stt.ex' AND o.routing_key='stt.drained'
      AND o.payload->>'turn_id'=s.turn_id
);

ALTER TABLE transcript_snapshots ADD COLUMN metadata jsonb;
ALTER TABLE snapshot_segments ADD COLUMN speaker_name text;

CREATE TABLE room_finalizations (
    room_id text PRIMARY KEY REFERENCES rooms,
    requested_at timestamptz NOT NULL,
    ended_by text NOT NULL CHECK (ended_by IN ('MANUAL', 'VERBAL_COMMAND_CONFIRMED', 'LEGACY')),
    requested_device_id text NOT NULL,
    stage text NOT NULL CHECK (stage IN ('DRAINING', 'LOSS', 'BUILDING', 'FAILED', 'READY')),
    snapshot_id text,
    job_id text UNIQUE,
    error_code text,
    FOREIGN KEY (room_id, requested_device_id) REFERENCES devices (room_id, device_id),
    FOREIGN KEY (room_id, snapshot_id) REFERENCES transcript_snapshots (room_id, snapshot_id),
    CHECK ((snapshot_id IS NULL) = (job_id IS NULL))
);

INSERT INTO room_finalizations (room_id, requested_at, ended_by, requested_device_id, stage)
SELECT r.room_id, COALESCE(r.ended_at, clock_timestamp()), 'LEGACY', d.device_id, 'DRAINING'
FROM rooms r JOIN LATERAL (
    SELECT device_id FROM devices
    WHERE room_id=r.room_id AND participant_id=r.coordinator_participant_id
    ORDER BY authorized_at, device_id LIMIT 1
) d ON true
WHERE r.state='FINALIZING';
