ALTER TABLE minutes_versions
    ADD COLUMN parent_version integer,
    ADD COLUMN revised_by text REFERENCES participants (participant_id),
    ADD COLUMN revision_note text,
    ADD CONSTRAINT minutes_previous_version FOREIGN KEY (snapshot_id, parent_version)
        REFERENCES minutes_versions (snapshot_id, version),
    ADD CONSTRAINT minutes_revision_author CHECK (
        (parent_version IS NULL AND revised_by IS NULL AND revision_note IS NULL)
        OR (parent_version IS NOT NULL AND parent_version = version - 1 AND revised_by IS NOT NULL)
    );

ALTER TABLE pdf_artifacts
    ADD COLUMN expired_at timestamptz,
    ADD COLUMN removed_at timestamptz;
