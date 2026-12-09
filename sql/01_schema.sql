-- Schema for the fintech data platform.
-- Tables are listed in dependency order: parents first, children after.

CREATE TABLE IF NOT EXISTS customers (
    id          INTEGER  PRIMARY KEY,
    name        TEXT     NOT NULL,
    email       TEXT     NOT NULL UNIQUE,
    signup_date DATE     NOT NULL,
    country     CHAR(2)  NOT NULL
);

CREATE TABLE IF NOT EXISTS merchants (
    id       INTEGER  PRIMARY KEY,
    name     TEXT     NOT NULL,
    category TEXT     NOT NULL
             CHECK (category IN ('food', 'retail', 'travel', 'utilities')),
    country  CHAR(2)  NOT NULL
);

CREATE TABLE IF NOT EXISTS transactions (
    id          INTEGER        PRIMARY KEY,
    customer_id INTEGER        NOT NULL REFERENCES customers (id),
    merchant_id INTEGER        NOT NULL REFERENCES merchants (id),
    amount      NUMERIC(12, 2) NOT NULL CHECK (amount > 0),
    currency    CHAR(3)        NOT NULL DEFAULT 'PHP',
    status      TEXT           NOT NULL
                CHECK (status IN ('completed', 'failed', 'pending')),
    created_at  TIMESTAMP      NOT NULL
);

-- Postgres indexes primary keys automatically, but not foreign key columns.
CREATE INDEX IF NOT EXISTS idx_transactions_customer_id ON transactions (customer_id);
CREATE INDEX IF NOT EXISTS idx_transactions_merchant_id ON transactions (merchant_id);
CREATE INDEX IF NOT EXISTS idx_transactions_created_at  ON transactions (created_at);