-- LeafLens schema, part 4: treatment guidance per disease.
-- The rows are inserted by the backend at start-up (backend/leaflens/knowledge.py) if they are missing.
-- They are DRAFT guidance until an agronomist reviews them (reviewed_by / reviewed_at stay empty until then).

CREATE TABLE IF NOT EXISTS treatments (
    disease_key TEXT PRIMARY KEY,
    name        TEXT        NOT NULL,
    symptoms    TEXT        NOT NULL,
    treatment   JSONB       NOT NULL,          -- list of steps
    prevention  JSONB       NOT NULL,          -- list of tips
    reviewed_by BIGINT      REFERENCES users (id),
    reviewed_at TIMESTAMPTZ,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
