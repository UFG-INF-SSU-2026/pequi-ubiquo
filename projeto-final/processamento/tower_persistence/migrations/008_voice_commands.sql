ALTER TABLE stt_progress
    ADD COLUMN voice_boundary bigint NOT NULL DEFAULT 0 CHECK (voice_boundary >= 0),
    ADD COLUMN voice_boundary_at timestamptz,
    ADD COLUMN voice_processed bigint NOT NULL DEFAULT 0 CHECK (voice_processed >= 0);

CREATE TABLE voice_prompts (
    prompt_id text PRIMARY KEY,
    turn_id text NOT NULL REFERENCES speaking_turns,
    room_version bigint NOT NULL,
    expires_at timestamptz NOT NULL,
    action text NOT NULL CHECK (action IN ('HANDOFF','RELEASE_TURN','END')),
    candidates text[] NOT NULL,
    resolved boolean NOT NULL DEFAULT false
);
CREATE INDEX voice_prompts_turn ON voice_prompts (turn_id) WHERE NOT resolved;
