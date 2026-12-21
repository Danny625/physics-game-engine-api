CREATE TABLE IF NOT EXISTS published (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name text NOT NULL, author text NOT NULL, layout jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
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
