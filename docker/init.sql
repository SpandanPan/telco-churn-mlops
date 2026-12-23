-- The monitoring tables. Postgres runs this once, the first time its volume is created.
-- src/db.py runs the same file (CREATE ... IF NOT EXISTS), so either side can create them.
CREATE TABLE IF NOT EXISTS predictions (
    id               SERIAL PRIMARY KEY,
    customer_id      TEXT NOT NULL,
    event_date       DATE NOT NULL,
    source           TEXT NOT NULL,             -- 'api' or 'batch'
    tenure_months    INTEGER,
    monthly_charges  DOUBLE PRECISION,
    support_calls    INTEGER,
    num_services     INTEGER,
    contract         TEXT,
    internet_service TEXT,
    payment_method   TEXT,
    senior_citizen   INTEGER,
    paperless_billing INTEGER,
    probability      DOUBLE PRECISION NOT NULL,
    prediction       INTEGER NOT NULL,
    model_version    TEXT NOT NULL,
    created_at       TIMESTAMP DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_predictions_date ON predictions (event_date);
CREATE TABLE IF NOT EXISTS drift_daily (
    event_date DATE NOT NULL,
    feature    TEXT NOT NULL,
    psi        DOUBLE PRECISION NOT NULL,
    status     TEXT NOT NULL,                   -- stable | watch | drift
    n          INTEGER NOT NULL,
    PRIMARY KEY (event_date, feature)
);
