-- Wiremit transfers: database schema (PostgreSQL 16)
--
-- Design notes
--   * Money is NUMERIC(12,2), never FLOAT, so cents are exact. All amounts are USD.
--   * Status is TEXT with a CHECK constraint instead of a Postgres ENUM, so adding
--     a status later is a simple constraint change.
--   * The database enforces the business rules itself (amount range, total,
--     recipient ownership), so bad data is rejected even if the API has a bug.

DROP TABLE IF EXISTS transfers;
DROP TABLE IF EXISTS recipients;
DROP TABLE IF EXISTS customers;

CREATE TABLE customers (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name  TEXT        NOT NULL,
    email      TEXT        NOT NULL,
    phone      TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Emails are unique regardless of case (Tendai@x.com and tendai@x.com clash).
CREATE UNIQUE INDEX customers_email_unique ON customers (lower(email));

CREATE TABLE recipients (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id  BIGINT      NOT NULL REFERENCES customers (id),
    full_name    TEXT        NOT NULL,
    phone        TEXT,
    country_code CHAR(2)     NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),

    -- Lets transfers reference (recipient id, customer id) as a pair; see below.
    UNIQUE (id, customer_id)
);

CREATE TABLE transfers (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id  BIGINT        NOT NULL REFERENCES customers (id),
    recipient_id BIGINT        NOT NULL,
    amount       NUMERIC(12,2) NOT NULL CHECK (amount BETWEEN 10.00 AND 1000.00),
    fee          NUMERIC(12,2) NOT NULL CHECK (fee >= 2.00),
    total        NUMERIC(12,2) NOT NULL,
    status       TEXT          NOT NULL DEFAULT 'PENDING'
                 CHECK (status IN ('PENDING', 'PAID', 'FAILED', 'CANCELLED')),
    created_at   TIMESTAMPTZ   NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ   NOT NULL DEFAULT now(),

    CHECK (total = amount + fee),

    -- The recipient must exist AND belong to this transfer's customer.
    -- A plain FK on recipient_id alone would allow another customer's recipient.
    FOREIGN KEY (recipient_id, customer_id) REFERENCES recipients (id, customer_id)
);

-- A customer's transfers, newest first (GET /customers/{id}/transfers).
CREATE INDEX transfers_customer_created_idx ON transfers (customer_id, created_at DESC);

-- Partial index: only PENDING rows, for the "stuck transfers" query.
CREATE INDEX transfers_pending_idx ON transfers (created_at) WHERE status = 'PENDING';
