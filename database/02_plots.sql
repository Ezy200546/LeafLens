-- LeafLens schema, part 2: a farmer's rice fields (plots).

CREATE TABLE IF NOT EXISTS plots (
    id            BIGSERIAL PRIMARY KEY,
    farmer_id     BIGINT        NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    name          TEXT          NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 80),
    area_hectares NUMERIC(8, 2) NOT NULL CHECK (area_hectares > 0 AND area_hectares <= 100000),
    rice_variety  TEXT,
    growth_stage  TEXT CHECK (growth_stage IS NULL OR growth_stage IN
                      ('nursery', 'transplanting', 'tillering', 'panicle_initiation',
                       'flowering', 'grain_filling', 'ripening', 'harvested')),
    planting_date DATE,
    district      TEXT,
    village       TEXT,
    notes         TEXT,
    status        TEXT          NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'fallow', 'harvested')),
    created_at    TIMESTAMPTZ   NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ   NOT NULL DEFAULT now()
);
-- A farmer cannot have two plots with the same name.
CREATE UNIQUE INDEX IF NOT EXISTS plots_farmer_name_uniq ON plots (farmer_id, lower(btrim(name)));
CREATE INDEX IF NOT EXISTS plots_farmer_idx ON plots (farmer_id, id DESC);
