-- LeafLens schema, part 5: reviews = a farmer consulting an agronomist about a report.

CREATE TABLE IF NOT EXISTS reviews (
    id            BIGSERIAL PRIMARY KEY,
    report_id     BIGINT      NOT NULL REFERENCES reports (id) ON DELETE CASCADE,
    reason        TEXT        NOT NULL CHECK (reason IN ('low_confidence', 'farmer_requested', 'farmer_disagreed')),
    farmer_note   TEXT,
    agronomist_id BIGINT      REFERENCES users (id),         -- currently assigned agronomist (NULL = shared queue)
    assigned_at   TIMESTAMPTZ,
    status        TEXT        NOT NULL DEFAULT 'awaiting' CHECK (status IN ('awaiting', 'in_review', 'answered')),
    diagnosis     TEXT,                                      -- disease key chosen by the agronomist
    advice        TEXT,
    answered_at   TIMESTAMPTZ,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT reviews_answer_complete CHECK (
        status <> 'answered'
        OR (diagnosis IS NOT NULL AND advice IS NOT NULL AND answered_at IS NOT NULL AND agronomist_id IS NOT NULL)
    )
);
-- A report can have only ONE open consultation at a time (but many answered ones over time).
CREATE UNIQUE INDEX IF NOT EXISTS reviews_one_open_per_report ON reviews (report_id)
    WHERE status IN ('awaiting', 'in_review');
CREATE INDEX IF NOT EXISTS reviews_agronomist_idx ON reviews (agronomist_id, status);
CREATE INDEX IF NOT EXISTS reviews_report_idx ON reviews (report_id, id);

-- Agronomists who declined or timed out on a review are never offered the same review again.
CREATE TABLE IF NOT EXISTS review_excluded (
    review_id     BIGINT NOT NULL REFERENCES reviews (id) ON DELETE CASCADE,
    agronomist_id BIGINT NOT NULL REFERENCES users (id),
    PRIMARY KEY (review_id, agronomist_id)
);
