# Data dictionary

All trading dates are dates without time zones. Audit timestamps are timezone aware.
Amounts are USD. Quantities are whole units. The sales change feed is append-only.

| Relation | Grain and meaning |
|---|---|
| raw.sales | One immutable delivery per positive seq. payload retains the complete source JSON including rejected rows. MAX(seq) is the committed watermark. |
| audit.files | One decoded inventory CSV per SHA-256 digest. content retains its header and original field values. |
| audit.rejects | One failure reason per source and record_key. For sales the key is seq. For inventory it is digest:CSV row number, counting the header as row one. |
| audit.runs | One successful refresh per run_id. history_days retains the replay horizon, loaded_at records transaction start, watermark and new_events measure feed progress, lines includes all statuses, revenue_usd includes paid lines only. Failed attempts roll back and appear in task logs. |
| staging.sales | Latest valid seq per line_id. sold_on is the original order date. sku is trimmed. quantity must be positive. unit_cents is the price per unit. status is paid, refunded or cancelled. |
| staging.inventory | Nonnegative closing units for each snapshot date, location and sku. Last received correction wins within a key. |
| analytics.customers | One customer_id with region and segment. Guest represents legacy orders without a customer ID. |
| analytics.products | One sku with product name, category and list_cents. Master data updates replace prior attributes (type 1). |
| analytics.calendar | One day between the earliest and latest transaction or snapshot. year and YYYY-MM month support grouping. |
| analytics.sales | One current order line, including order_id (prefix before the first hyphen), customer_id and amount_usd before status filtering. One order can contain several lines. |
| analytics.inventory | Historical snapshot fact at staging grain. Units are additive across products and locations on the same date only. |
| analytics.current_stock | Most recent snapshot per location and sku. Different keys may have different dates. |
| analytics.daily_revenue | Paid line amounts aggregated by sold_on and sku. Refunded and cancelled amounts are excluded entirely. |

## Business assumptions

The simulation uses a fixed seed, a weekend demand uplift, 200 customer
profiles, eight products, two stocking sites and next-day replenishments.
Stock is illustrative. Sales do not include a fulfillment site and cannot
support shipment-level reconciliation. Returns are full-order adjustments.
Tax, shipping, discounts, procurement costs and currency conversion are out of scope.
No personal information is collected.
