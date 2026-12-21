CREATE TABLE IF NOT EXISTS published (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name text NOT NULL, author text NOT NULL, layout jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
-- Older levels get a full grace period because past plays weren't tracked.
ALTER TABLE published ADD COLUMN IF NOT EXISTS last_played_at timestamptz NOT NULL DEFAULT now();
ALTER TABLE published ADD COLUMN IF NOT EXISTS publisher_key bytea;
CREATE INDEX IF NOT EXISTS layout_hash ON published USING hash (layout);

CREATE TABLE IF NOT EXISTS attempts (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    token text UNIQUE NOT NULL,
    level_id bigint NOT NULL REFERENCES published(id),
    player text NOT NULL,
    expires timestamptz NOT NULL DEFAULT now() + interval '2 hours',
    score integer CHECK (score >= 0),
    completed timestamptz
);
CREATE INDEX IF NOT EXISTS ranking ON attempts(level_id, score DESC, id)
    WHERE score IS NOT NULL;
CREATE INDEX IF NOT EXISTS abandoned ON attempts(expires) WHERE score IS NULL;

-- Bring existing boards down to eight runs without touching open sessions.
WITH ranked AS (
    SELECT id, row_number() OVER (PARTITION BY level_id ORDER BY score DESC, id) AS place
    FROM attempts WHERE score IS NOT NULL
)
DELETE FROM attempts USING ranked WHERE attempts.id = ranked.id AND ranked.place > 8;
