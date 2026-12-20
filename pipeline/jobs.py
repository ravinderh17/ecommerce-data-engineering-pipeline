"""Transactional warehouse build shared by CLI and Airflow."""

import os
import subprocess
import sys
from itertools import groupby
from pathlib import Path
from pipeline.generate import generate, CUSTOMERS, PRODUCTS
from pipeline.load import ROOT, load, connect, inventory as load_inventory
from pipeline.source import sales_api


def check(db):
    db.execute((ROOT / "sql/quality.sql").read_text())


def refresh(db, days=90):
    if days is None:
        days = 90
        if db.execute("SELECT to_regclass('audit.runs')").fetchone()[0]:
            previous = db.execute(
                "SELECT to_jsonb(r)->>'history_days' FROM audit.runs r ORDER BY run_id DESC LIMIT 1"
            ).fetchone()[0]
            if previous:
                days = int(previous)
    if days < 1:
        raise ValueError("HISTORY_DAYS must be positive")
    events, inventory = generate(days)
    with sales_api(events) as url, db.transaction():
        count = load(db, url, (ROOT / "data/inventory.csv").read_text())
        header, *rows = inventory.splitlines(keepends=True)
        for _, batch in groupby(rows, key=lambda row: row.split(",", 1)[0]):
            load_inventory(db, header + "".join(batch))
        if db.execute("SELECT max(seq) FROM raw.sales").fetchone()[0] != len(events):
            raise ValueError("Feed has regressed")
        db.execute((ROOT / "sql/mart.sql").read_text())
        with db.cursor() as cur:
            cur.executemany(
                """INSERT INTO analytics.customers VALUES (%s,%s,%s)
            ON CONFLICT(customer_id) DO UPDATE SET region=excluded.region,segment=excluded.segment""",
                CUSTOMERS + [("Guest", "Unknown", "Guest")],
            )
            cur.executemany(
                """INSERT INTO analytics.products VALUES (%s,%s,%s,%s)
            ON CONFLICT(sku) DO UPDATE SET product=excluded.product,category=excluded.category,list_cents=excluded.list_cents""",
                PRODUCTS,
            )
        check(db)
        result = db.execute(
            """INSERT INTO audit.runs(history_days,watermark,new_events,lines,revenue_usd)
        SELECT %s,(SELECT max(seq) FROM raw.sales),%s,count(*),
        coalesce(sum(amount_usd) FILTER (WHERE status='paid'),0) FROM analytics.sales
        RETURNING watermark,new_events,lines,revenue_usd""",
            (days, count),
        ).fetchone()
        print("Watermark, new events, sales lines, paid USD:", result)
        return result


def ingest():
    with connect() as db:
        refresh(
            db, int(os.environ["HISTORY_DAYS"]) if os.getenv("HISTORY_DAYS") else None
        )


def validate():
    with connect() as db:
        check(db)


def export():
    folder = Path(os.getenv("EXPORT_DIR", ROOT / "exports"))
    folder.mkdir(exist_ok=True, parents=True)
    with connect() as db, db.transaction():
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        check(db)
        for view in (
            "sales",
            "customers",
            "products",
            "calendar",
            "inventory",
            "daily_revenue",
            "current_stock",
        ):
            path = folder / f"{view}.csv"
            temp = path.with_suffix(".tmp")
            with db.cursor() as cur, temp.open("wb") as out:
                with cur.copy(
                    f"COPY (SELECT * FROM analytics.{view} ORDER BY 1,2,3) TO STDOUT WITH CSV HEADER"
                ) as rows:
                    for block in rows:
                        out.write(block)
            temp.replace(path)
    subprocess.run(
        [sys.executable, str(ROOT / "scripts/summary.py")],
        check=True,
        env={**os.environ, "EXPORT_DIR": str(folder)},
    )
