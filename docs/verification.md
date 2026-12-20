# Verification record

Reproduce with Python 3.12, a fresh database and the default HISTORY_DAYS=90.
The tests create and remove independent databases. These are observed results
from the local PostgreSQL integration run, with the amount in USD.

| Scenario | Committed sequence | New deliveries | Current lines | Paid revenue |
|---|---:|---:|---:|---:|
| One generated day | 48 | 48 | 45 | 1,843.59 |
| Extend to two days | 89 | 41 | 85 | 3,472.74 |
| Repeat second day | 89 | 0 | 85 | 3,472.74 |
| Fresh 90 days | 2,471 | 2,471 | 2,379 | 89,226.67 |
| Repeat full history | 2,471 | 0 | 2,379 | 89,226.67 |

The 92-event difference between the 90-day feed and current lines consists
of 90 repeated deliveries, one refund update and one rejected sale. Stock
history has 1,443 valid snapshots and one reject. The independent HTML
summary reads CSVs and cross-checks paid amounts with daily_revenue.
It reported 1,230 paid orders and 414 current units.

To inspect the latest successful refresh, run this SQL in the ecommerce database.

```sql
SELECT watermark, new_events, lines, revenue_usd
FROM audit.runs ORDER BY run_id DESC LIMIT 1;

SELECT source, count(*) FROM audit.rejects GROUP BY source;

SELECT count(DISTINCT order_id), sum(amount_usd)
FROM analytics.sales WHERE status = 'paid';

SELECT sum(units) FROM analytics.current_stock;
```
