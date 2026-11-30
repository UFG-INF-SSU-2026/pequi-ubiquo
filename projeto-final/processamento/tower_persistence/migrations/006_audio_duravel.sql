ALTER TABLE speaking_turns
    ADD COLUMN last_attempted_seq bigint NOT NULL DEFAULT -1 CHECK (last_attempted_seq >= -1),
    ADD COLUMN last_reported_seq bigint NOT NULL DEFAULT -1 CHECK (last_reported_seq >= -1),
    ADD COLUMN replay_until timestamptz,
    ADD COLUMN capture_tail_unknown boolean NOT NULL DEFAULT false;

ALTER TABLE capture_gaps DROP CONSTRAINT capture_gaps_disposition_check;
ALTER TABLE capture_gaps ADD CONSTRAINT capture_gaps_disposition_check
    CHECK (disposition IN ('PENDING', 'RECOVERED', 'IRRECOVERABLE', 'ACCEPTED'));

ALTER TABLE outbox
    ADD COLUMN audio_turn_id text,
    ADD COLUMN audio_chunk_seq bigint,
    ADD FOREIGN KEY (audio_turn_id, audio_chunk_seq) REFERENCES audio_frames MATCH FULL;
