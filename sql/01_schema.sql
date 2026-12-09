-- Schema for the fintech data platform.
-- Tables are listed in dependency order: parents first, children after.

CREATE TABLE IF NOT EXISTS customers (
    id          INTEGER  PRIMARY KEY,
    name        TEXT     NOT NULL,
    email       TEXT     NOT NULL UNIQUE,
    signup_date DATE     NOT NULL,
    country     CHAR(2)  NOT NULL
);

-- Next, add merchants (no dependencies), then transactions, e.g.:
--   customer_id INTEGER NOT NULL REFERENCES customers (id),
--   merchant_id INTEGER NOT NULL REFERENCES merchants (id)