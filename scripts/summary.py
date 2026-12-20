"""Render an offline HTML proof from the exported Power BI tables."""

from collections import Counter
from csv import DictReader
from decimal import Decimal
from html import escape
from pathlib import Path

import os

folder = Path(os.getenv("EXPORT_DIR", "exports"))


def read(name):
    with (folder / f"{name}.csv").open() as stream:
        return list(DictReader(stream))


def bars(values):
    maximum = max(values.values(), default=0) or 1
    return "".join(
        f'<div class="row"><span>{escape(key)}</span><div><i style="width:{100 * value / maximum:.2f}%"></i></div><strong>${value:,.2f}</strong></div>'
        for key, value in values.items()
    )


products = {p["sku"]: p["product"] for p in read("products")}
paid = [r for r in read("sales") if r["status"] == "paid"]
orders = len({r["order_id"] for r in paid})
months = Counter()
items = Counter()
for row in paid:
    amount = Decimal(row["amount_usd"])
    months[row["sold_on"][:7]] += amount
    items[products[row["sku"]]] += amount
total = sum(months.values())
if total != sum(Decimal(r["revenue_usd"]) for r in read("daily_revenue")):
    raise ValueError("Export totals disagree")
units = sum(int(r["units"]) for r in read("current_stock"))
print(f"Revenue USD {total}, paid orders {orders}, stock {units}")
cards = [
    ("Paid revenue", f"${total:,.2f}"),
    ("Paid orders", f"{orders:,}"),
    ("Average order", f"${total / orders:,.2f}" if orders else "N/A"),
    ("Units on hand", str(units)),
]
html = """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Store performance</title>
<style>
body{font:16px system-ui;color:#15354a;background:#eff4f6;margin:5% auto;max-width:960px;padding:0 16px}
small{color:#007c78;letter-spacing:2px;font-weight:700}h1{font-size:36px;margin:8px 0 24px}
section,article{background:white;padding:20px;border-radius:12px}header{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}
b{display:block;font-size:26px;margin-top:6px}section{margin-top:16px}h2{margin:0 0 15px;font-size:19px}
.row{display:grid;grid-template-columns:1fr 3fr 1fr;align-items:center;gap:12px;margin:10px 0;font-size:14px}
strong{text-align:right}i{display:block;background:#007c78;height:14px;border-radius:3px}section:last-of-type i{background:#345f88}
</style><small>STORE OPERATIONS · SYNTHETIC DATA</small><h1>Revenue & inventory</h1>"""
html += (
    "<header>"
    + "".join(f"<article>{key}<b>{value}</b></article>" for key, value in cards)
    + "</header>"
)
html += f"<section><h2>Paid revenue by month</h2>{bars(dict(sorted(months.items())))}</section>"
html += f"<section><h2>Paid revenue by product</h2>{bars(dict(items.most_common()))}</section>"
html += "<p>USD · Boundary months may be partial. Refunds and cancellations excluded. Stock uses the latest snapshot for each site and SKU.</p>"
(folder / "summary.html").write_text(html)
