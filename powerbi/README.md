# Store operations report

After a successful export download the CSVs from Codespaces to one Windows
folder. Use Power BI Desktop **Get Data → Text/CSV** and retain the file stems
as table names. In Transform Data set all IDs, SKU and month to Text (including
the numeric-looking legacy order IDs), day/sold_on/snapshot to Date and
amount_usd to Fixed Decimal Number using English (United States). Set counts
and cents to Whole Number. Import theme.json under View → Themes.

Use single-direction one-to-many relationships from the left column to each
listed target. Disable automatic date tables and mark calendar using day.

| Unique key | Foreign keys |
|---|---|
| products.sku | sales.sku, inventory.sku, current_stock.sku |
| customers.customer_id | sales.customer_id |
| calendar.day | sales.sold_on, inventory.snapshot |

Keep current_stock independent of time filters. Omit daily_revenue from
the model. It is a separate control total for reconciliation. Create each
blank-line-separated expression in measures.dax as a separate New measure.
Format currency as USD and rates as percentages.

## Layout for 1280 × 720 pages

1. **Revenue** • Add month and category slicers along the top. Place paid
   revenue, paid orders, average order value and revenue growth in four cards.
   Below them use a daily line chart and descending product revenue bars.
   Compare complete months only. The first and last months are partial.
2. **Returns** • Use region and segment slicers. Pair refunded value and
   refund rate with a category-by-region matrix and a monthly return trend.
   Refunds restate the original sale day. Exclude status slicers from KPIs.
3. **Stock** • Show stock units, low and zero location/SKU counts and list
   value. Place a location-by-product matrix under the cards with red for zero
   and amber for one to five. Use inventory for a daily unit trend and require
   a single SKU selection. Never sum snapshot balances across dates.
   List price is a retail estimate, not procurement cost.

Validate the unfiltered paid total against audit.runs before sharing. To
refresh, replace the same local files after the next successful run and
select Refresh. No database port or cloud gateway is required for file import.
