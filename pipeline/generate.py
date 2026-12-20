"""Deterministic history. Each day extends the same immutable event prefix."""

import json
from datetime import date, timedelta
from random import Random

from pipeline.load import ROOT

START = date(2026, 1, 3)
PRODUCTS = [
    ("A", "Travel mug", "Home", 1250),
    ("B", "Canvas bag", "Travel", 800),
    ("C", "Coffee press", "Home", 2599),
    ("D", "Desk lamp", "Home", 3299),
    ("E", "Day pack", "Travel", 4599),
    ("F", "USB hub", "Tech", 2150),
    ("G", "Wireless mouse", "Tech", 1899),
    ("H", "Earbuds", "Tech", 3999),
]
CUSTOMERS = [
    (
        f"C{i:03}",
        ("West", "South", "East", "Midwest")[i % 4],
        "Business" if i % 7 == 0 else "Consumer",
    )
    for i in range(1, 201)
]


def generate(days=90):
    rng = Random(731)
    events = json.loads((ROOT / "data/sales.json").read_text())
    inventory = ["snapshot,location,sku,units"]
    stock = {
        (site, p[0]): rng.randint(10, 50) for site in ("East", "West") for p in PRODUCTS
    }
    for day in range(days):
        today = START + timedelta(days=day)
        for n in range(rng.randint(9, 18) + (6 if today.weekday() > 4 else 0)):
            customer = rng.choice(CUSTOMERS)[0]
            order = f"O{day:04}{n:03}"
            sold = today - timedelta(days=3) if n == 0 else today
            status = rng.choices(["paid", "cancelled", "refunded"], [90, 4, 6])[0]
            for i, (sku, _, _, price) in enumerate(
                rng.sample(PRODUCTS, rng.choice([1, 1, 2, 3]))
            ):
                qty = rng.choice([1, 1, 1, 2, 3])
                events.append(
                    dict(
                        seq=len(events) + 1,
                        line_id=f"{order}-{i}",
                        customer_id=customer,
                        sold_on=sold.isoformat(),
                        sku=sku,
                        quantity=qty,
                        unit_cents=price,
                        status=status,
                    )
                )
                if status == "paid":
                    key = (rng.choice(["East", "West"]), sku)
                    stock[key] = max(0, stock[key] - qty)
        # Repeat a business record with a fresh delivery sequence.
        events.append(dict(events[-1], seq=len(events) + 1))
        for key, units in stock.items():
            inventory.append(f"{today},{key[0]},{key[1]},{units}")
            if units < 6:
                stock[key] += 35
    return events, "\n".join(inventory) + "\n"
