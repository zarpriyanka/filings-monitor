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
