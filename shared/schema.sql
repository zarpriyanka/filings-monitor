CREATE TABLE IF NOT EXISTS releases (
    id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    release_number TEXT        NOT NULL UNIQUE,
    title          TEXT        NOT NULL,
    published_on   DATE        NOT NULL,
    url            TEXT        NOT NULL,
    body           TEXT        NOT NULL,
    s3_key         TEXT        NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_releases_published_on ON releases (published_on DESC);

-- What the AI step worked out. One row per release, kept apart from the facts above.
CREATE TABLE IF NOT EXISTS analyses (
    release_id     BIGINT PRIMARY KEY REFERENCES releases (id) ON DELETE CASCADE,
    summary        TEXT        NOT NULL,
    companies      TEXT[]      NOT NULL,
    topic          TEXT        NOT NULL,
    severity       TEXT        NOT NULL CHECK (severity IN ('low', 'medium', 'high')),
    model          TEXT        NOT NULL,
    prompt_version INTEGER     NOT NULL,
    body_md5       TEXT        NOT NULL,
    analyzed_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_analyses_topic ON analyses (topic);
