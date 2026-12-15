-- LeafLens schema, part 3: reports = one scanned leaf photo and what the model said (the diagnosis history).

CREATE TABLE IF NOT EXISTS reports (
    id            BIGSERIAL PRIMARY KEY,
    farmer_id     BIGINT      NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    plot_id       BIGINT      REFERENCES plots (id) ON DELETE SET NULL,   -- deleting a plot keeps its history
    image         TEXT        NOT NULL,                                   -- file name in backend/data/uploads
    predicted     TEXT        NOT NULL,                                   -- disease key, see treatments
    confidence    DOUBLE PRECISION NOT NULL CHECK (confidence BETWEEN 0 AND 1),
    probs         JSONB       NOT NULL,                                   -- probability of every class
    model_version TEXT        NOT NULL,                                   -- which weights produced it
    quality       JSONB       NOT NULL,                                   -- sharpness, brightness, size
    notes         TEXT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS reports_farmer_idx ON reports (farmer_id, id DESC);
CREATE INDEX IF NOT EXISTS reports_plot_idx   ON reports (plot_id);

-- Timeline shown under a report: scan result, consultation requested, agronomist assigned, answer...
CREATE TABLE IF NOT EXISTS report_events (
    id        BIGSERIAL PRIMARY KEY,
    report_id BIGINT      NOT NULL REFERENCES reports (id) ON DELETE CASCADE,
    ts        TIMESTAMPTZ NOT NULL DEFAULT now(),
    kind      TEXT        NOT NULL,
    text      TEXT        NOT NULL
);
CREATE INDEX IF NOT EXISTS report_events_report_idx ON report_events (report_id, id);
