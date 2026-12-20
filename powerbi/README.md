# Store operations • Power BI Desktop

## Open the generated project

1. Run `make bundle` after a successful demo or scheduled export. Download
   exports/Store.zip and use **Extract All** into a short folder such as
   C:\Store. Keep the two Store subfolders beside Store.pbip.
2. Open Store.pbip in current Power BI Desktop on a supported Windows PC.
   If required enable Power BI project and enhanced report format (PBIR)
   features in File → Options and settings → Options → Preview features,
   then restart Desktop.
3. Choose **Home → Refresh**. Power Query decompresses the six embedded
   CSV tables locally. No database credentials, file path edits or gateway
   are needed. Use **View → Themes → Browse for themes** to select
   powerbi/theme.json. Check the three tabs and Model view.
4. With no filters, reconcile paid revenue and order count against
   exports/summary.html. On day 90 expect $89,226.67, 1,230 paid orders
   and 414 units. On day 91 expect $90,197.43, 1,242 and 376. Save a copy
   as PBIX after verification.
5. Refresh rereads the embedded snapshot. Generate a new archive in a new
   folder for new data. To retain custom edits across runs use the CSV
   import option below and replace the files at stable paths.

The project is generated from source. Its report JSON was schema-checked
and the embedded data was tested in Linux. DAX evaluation, Desktop import
and visual rendering require a Windows check. If Desktop rejects a project
file use the CSV fallback and keep the exact error for diagnosis.

## Included report pages

| Page | Slicer | Cards | Charts |
|---|---|---|---|
| Revenue | Month | Paid revenue, orders, average order, growth | Daily revenue trend and revenue by product |
| Returns | Segment | Refunded value, refund rate, paid orders and revenue | Region comparison and monthly refund rate |
| Inventory | Product | Latest units, low and zero counts and retail list value | Current stock by site and historical units by day |

Select a single complete month for growth calculations. Clear slicers
before reconciliation. Stock cards ignore the date dimension by design.

## CSV fallback and custom layouts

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
