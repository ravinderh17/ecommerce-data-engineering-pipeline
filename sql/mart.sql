CREATE TABLE IF NOT EXISTS analytics.products (
    sku text PRIMARY KEY, product text NOT NULL, category text NOT NULL,
    list_cents integer NOT NULL CHECK(list_cents > 0)
);
CREATE TABLE IF NOT EXISTS analytics.customers (
    customer_id text PRIMARY KEY, region text NOT NULL, segment text NOT NULL
);
CREATE INDEX IF NOT EXISTS sales_date_sku ON staging.sales(sold_on,sku);
CREATE INDEX IF NOT EXISTS stock_latest ON staging.inventory(location,sku,snapshot DESC);

CREATE OR REPLACE VIEW analytics.sales AS
SELECT line_id, split_part(line_id,'-',1) AS order_id,
       coalesce(payload->>'customer_id','Guest') AS customer_id,
       sold_on, sku, quantity, status, unit_cents,
       round(quantity * unit_cents / 100.0,2) AS amount_usd
FROM staging.sales JOIN raw.sales USING(seq);

CREATE OR REPLACE VIEW analytics.inventory AS SELECT * FROM staging.inventory;
CREATE OR REPLACE VIEW analytics.calendar AS
SELECT d::date AS day, extract(year from d)::int AS year, to_char(d,'YYYY-MM') AS month
FROM generate_series(
    least((SELECT min(sold_on) FROM staging.sales),(SELECT min(snapshot) FROM staging.inventory))::timestamp,
    greatest((SELECT max(sold_on) FROM staging.sales),(SELECT max(snapshot) FROM staging.inventory))::timestamp,
    interval '1 day') d;

CREATE TABLE IF NOT EXISTS audit.runs (
    run_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    loaded_at timestamptz DEFAULT now(), watermark bigint NOT NULL,
    new_events int NOT NULL, lines bigint NOT NULL, revenue_usd numeric NOT NULL
);
ALTER TABLE audit.runs ADD COLUMN IF NOT EXISTS history_days integer CHECK(history_days > 0);
