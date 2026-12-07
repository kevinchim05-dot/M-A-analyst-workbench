-- SQLite schema for the workbench. The weekly job owns this database;
-- the website only ever reads JSON exported from it.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS company (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL UNIQUE,
    ticker      TEXT,
    cik         TEXT,               -- SEC Central Index Key
    sector      TEXT,               -- key from config/sectors.yaml
    country     TEXT,
    description TEXT
);

-- Every fact on the site points back to where it came from.
CREATE TABLE IF NOT EXISTS source (
    id           INTEGER PRIMARY KEY,
    url          TEXT NOT NULL UNIQUE,
    filing_type  TEXT,              -- e.g. 8-K, S-4, DEFM14A, press_release
    filed_date   TEXT,              -- ISO date
    retrieved_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS deal (
    id                    INTEGER PRIMARY KEY,
    slug                  TEXT NOT NULL UNIQUE,
    acquirer_id           INTEGER NOT NULL REFERENCES company(id),
    target_id             INTEGER NOT NULL REFERENCES company(id),
    sector                TEXT NOT NULL,
    announced_date        TEXT,
    closed_date           TEXT,
    status                TEXT NOT NULL
        CHECK (status IN ('rumoured', 'announced', 'pending', 'completed', 'terminated')),
    -- 1 Strategy, 2 Sourcing, 3 Valuation/LOI, 4 Diligence, 5 Signing/Closing, 6 PMI
    workflow_stage        INTEGER CHECK (workflow_stage BETWEEN 1 AND 6),
    deal_value_usd_m      REAL,
    consideration         TEXT CHECK (consideration IN ('cash', 'stock', 'mixed')),
    offer_price_per_share REAL,
    premium_pct           REAL,
    verified              INTEGER NOT NULL DEFAULT 0,  -- 1 once checked against a source
    notes                 TEXT
);

CREATE TABLE IF NOT EXISTS deal_source (
    deal_id   INTEGER NOT NULL REFERENCES deal(id) ON DELETE CASCADE,
    source_id INTEGER NOT NULL REFERENCES source(id),
    PRIMARY KEY (deal_id, source_id)
);

-- Advisors and other parties (banks, law firms) on each side of a deal.
CREATE TABLE IF NOT EXISTS deal_party (
    id      INTEGER PRIMARY KEY,
    deal_id INTEGER NOT NULL REFERENCES deal(id) ON DELETE CASCADE,
    name    TEXT NOT NULL,
    role    TEXT NOT NULL
        CHECK (role IN ('financial_advisor', 'legal_advisor', 'financing', 'other')),
    side    TEXT CHECK (side IN ('acquirer', 'target'))
);

CREATE TABLE IF NOT EXISTS financial_period (
    id          INTEGER PRIMARY KEY,
    company_id  INTEGER NOT NULL REFERENCES company(id),
    period_end  TEXT NOT NULL,
    period_type TEXT NOT NULL CHECK (period_type IN ('FY', 'Q', 'LTM')),
    currency    TEXT NOT NULL DEFAULT 'USD',
    revenue     REAL,
    ebitda      REAL,
    net_income  REAL,
    total_debt  REAL,
    cash        REAL,
    shares_out  REAL,
    source_id   INTEGER REFERENCES source(id),
    UNIQUE (company_id, period_end, period_type)
);

CREATE TABLE IF NOT EXISTS signal (
    id         INTEGER PRIMARY KEY,
    company_id INTEGER NOT NULL REFERENCES company(id),
    date       TEXT NOT NULL,
    summary    TEXT NOT NULL,
    source_id  INTEGER REFERENCES source(id)
);

CREATE TABLE IF NOT EXISTS valuation_run (
    id               INTEGER PRIMARY KEY,
    deal_id          INTEGER NOT NULL REFERENCES deal(id) ON DELETE CASCADE,
    model_key        TEXT NOT NULL,        -- key from the engine's model registry
    assumptions_json TEXT NOT NULL,
    outputs_json     TEXT NOT NULL,
    created_at       TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Cache of every AI call, so the same input is never paid for twice.
CREATE TABLE IF NOT EXISTS ai_output (
    id          INTEGER PRIMARY KEY,
    task        TEXT NOT NULL,             -- key from config/providers.yaml
    provider    TEXT NOT NULL,
    model       TEXT NOT NULL,
    prompt_hash TEXT NOT NULL,
    input_hash  TEXT NOT NULL,
    output      TEXT NOT NULL,
    verified    INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (task, model, prompt_hash, input_hash)
);
