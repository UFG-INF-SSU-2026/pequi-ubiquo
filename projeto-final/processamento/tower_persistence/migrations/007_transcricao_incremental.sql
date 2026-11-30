ALTER TABLE transcript_segments ADD COLUMN final_sequence bigint GENERATED ALWAYS AS IDENTITY;
CREATE UNIQUE INDEX transcript_final_sequence ON transcript_segments (final_sequence);

CREATE TABLE stt_progress (
    turn_id text PRIMARY KEY REFERENCES speaking_turns,
    cursor_sample bigint NOT NULL CHECK (cursor_sample >= 0),
    revision integer NOT NULL CHECK (revision >= 0),
    drained_at timestamptz
);
