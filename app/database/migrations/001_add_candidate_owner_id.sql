ALTER TABLE candidates
ADD COLUMN IF NOT EXISTS owner_id INTEGER NULL;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'fk_candidates_owner_id_users'
    ) THEN
        ALTER TABLE candidates
        ADD CONSTRAINT fk_candidates_owner_id_users
        FOREIGN KEY (owner_id)
        REFERENCES users(id);
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS ix_candidates_owner_id
ON candidates(owner_id);