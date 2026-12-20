DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM analytics.sales)
       OR NOT EXISTS (SELECT FROM analytics.current_stock) THEN
        RAISE EXCEPTION 'Empty sales or inventory';
    END IF;
    IF EXISTS (SELECT FROM analytics.sales s
               LEFT JOIN analytics.products USING(sku)
               LEFT JOIN analytics.customers USING(customer_id)
               WHERE product IS NULL OR region IS NULL)
       OR EXISTS (SELECT FROM staging.inventory LEFT JOIN analytics.products USING(sku)
                  WHERE product IS NULL) THEN
        RAISE EXCEPTION 'Missing dimension';
    END IF;
    IF (SELECT count(*) FROM raw.sales) <> (SELECT max(seq) FROM raw.sales)
       OR (SELECT sum(amount_usd) FROM analytics.sales WHERE status='paid')
          IS DISTINCT FROM (SELECT sum(revenue_usd) FROM analytics.daily_revenue) THEN
        RAISE EXCEPTION 'Sales reconciliation failed';
    END IF;
END $$;
