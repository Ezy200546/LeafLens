-- LeafLens schema, part 1: accounts.
-- Every file in this folder is safe to run again and again (IF NOT EXISTS), so it can be used both by
-- docker-compose (first start) and by `python scripts/init_db.py` (any time, e.g. after pulling new files).

CREATE TABLE IF NOT EXISTS users (
    id               BIGSERIAL PRIMARY KEY,
    name             TEXT        NOT NULL CHECK (length(btrim(name)) BETWEEN 2 AND 100),
    role             TEXT        NOT NULL CHECK (role IN ('farmer', 'agronomist', 'admin')),
    email            TEXT        NOT NULL,
    pw_hash          TEXT        NOT NULL,
    phone            TEXT,
    district         TEXT,
    village          TEXT,
    farmer_id_number TEXT,                       -- optional, NOT verified (future feature)
    lat              DOUBLE PRECISION CHECK (lat IS NULL OR lat BETWEEN -90 AND 90),
    lon              DOUBLE PRECISION CHECK (lon IS NULL OR lon BETWEEN -180 AND 180),
    -- Agronomists: pending | approved | rejected | suspended.  Farmers and admins: active | disabled.
    status           TEXT        NOT NULL DEFAULT 'active',
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT users_email_unique    UNIQUE (email),
    CONSTRAINT users_email_lowercase CHECK (email = lower(email)),
    CONSTRAINT users_status_valid CHECK (
        (role = 'agronomist' AND status IN ('pending', 'approved', 'rejected', 'suspended'))
        OR (role IN ('farmer', 'admin') AND status IN ('active', 'disabled'))
    )
);
CREATE INDEX IF NOT EXISTS users_role_status_idx ON users (role, status);

-- Extra details an agronomist submits for verification (one row per agronomist).
CREATE TABLE IF NOT EXISTS agronomist_profiles (
    user_id           BIGINT PRIMARY KEY REFERENCES users (id) ON DELETE CASCADE,
    qualification     TEXT        NOT NULL,
    institution       TEXT        NOT NULL,
    experience_years  INTEGER     NOT NULL CHECK (experience_years BETWEEN 0 AND 70),
    bio               TEXT        NOT NULL,
    document_path     TEXT,                      -- random file name inside backend/data/documents (private)
    document_name     TEXT,                      -- original file name, for display only
    document_type     TEXT,                      -- application/pdf, image/png or image/jpeg
    submitted_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    reviewed_at       TIMESTAMPTZ,
    reviewed_by       BIGINT REFERENCES users (id),
    rejection_reason  TEXT,                      -- internal note, never shown to the applicant
    suspended_at      TIMESTAMPTZ,
    suspended_by      BIGINT REFERENCES users (id),
    suspension_reason TEXT
);
