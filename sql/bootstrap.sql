CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS audit;
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS analytics;

CREATE TABLE IF NOT EXISTS raw.sales (
    seq bigint PRIMARY KEY CHECK (seq > 0),
    payload jsonb NOT NULL
);
CREATE TABLE IF NOT EXISTS audit.files (
    digest text PRIMARY KEY,
    content text NOT NULL
);
CREATE TABLE IF NOT EXISTS audit.rejects (
    source text, record_key text, reason text NOT NULL,
    PRIMARY KEY (source, record_key)
);
CREATE TABLE IF NOT EXISTS staging.sales (
    line_id text PRIMARY KEY,
    seq bigint REFERENCES raw.sales,
    sold_on date NOT NULL,
    sku text NOT NULL,
    quantity integer NOT NULL CHECK (quantity > 0),
    unit_cents bigint NOT NULL CHECK (unit_cents >= 0),
    status text NOT NULL CHECK (status IN ('paid','cancelled','refunded'))
);
CREATE TABLE IF NOT EXISTS staging.inventory (
    snapshot date, location text, sku text,
    units integer NOT NULL CHECK (units >= 0),
    PRIMARY KEY (snapshot, location, sku)
);
CREATE OR REPLACE VIEW analytics.daily_revenue AS
SELECT sold_on, sku, round(sum(quantity * unit_cents) / 100.00, 2) AS revenue_usd
FROM staging.sales WHERE status = 'paid'
GROUP BY sold_on, sku;

CREATE OR REPLACE VIEW analytics.current_stock AS
SELECT DISTINCT ON (location, sku) location, sku, snapshot, units
FROM staging.inventory ORDER BY location, sku, snapshot DESC;
