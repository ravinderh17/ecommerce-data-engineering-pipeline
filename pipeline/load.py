import csv
import hashlib
import io
import os
import json
from datetime import date
from pathlib import Path
from urllib.request import urlopen

import psycopg
from psycopg.types.json import Jsonb

ROOT = Path(__file__).resolve().parents[1]


def connect(dbname="ecommerce"):
    config = dict(
        line.split("=", 1)
        for line in (
            (ROOT / ".env").read_text().splitlines()
            if (ROOT / ".env").exists() and "WAREHOUSE_PASSWORD" not in os.environ
            else []
        )
        if "=" in line and not line.startswith("#")
    )
    config.update(os.environ)
    return psycopg.connect(
        host=config.get("WAREHOUSE_HOST", "127.0.0.1"),
        port=int(config.get("WAREHOUSE_PORT", 55432)),
        user="postgres",
        password=config["WAREHOUSE_PASSWORD"],
        dbname=dbname,
        connect_timeout=5,
        autocommit=True,
    )


def label(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("missing identifier")
    return value.strip()


def sale(row):
    qty, price = row["quantity"], row["unit_cents"]
    if (
        type(qty) is not int
        or not 1 <= qty <= 10**6
        or type(price) is not int
        or not 0 <= price <= 10**10
    ):
        raise ValueError("invalid quantity or price")
    if row["status"] not in ("paid", "refunded", "cancelled"):
        raise ValueError("unknown status")
    return (
        label(row["line_id"]),
        row["seq"],
        date.fromisoformat(row["sold_on"]),
        label(row["sku"]),
        qty,
        price,
        row["status"],
    )


def reject(db, source, key, error):
    db.execute(
        "INSERT INTO audit.rejects VALUES (%s,%s,%s)", (source, str(key), str(error))
    )


def inventory(db, content):
    digest = hashlib.sha256(content.encode()).hexdigest()
    if not db.execute(
        "INSERT INTO audit.files VALUES (%s,%s) ON CONFLICT DO NOTHING",
        (digest, content),
    ).rowcount:
        return
    reader = csv.DictReader(io.StringIO(content), strict=True)
    if reader.fieldnames != ["snapshot", "location", "sku", "units"]:
        raise ValueError("unexpected inventory header")
    for index, row in enumerate(reader, 2):
        try:
            if None in row or not 0 <= (units := int(row["units"])) <= 2147483647:
                raise ValueError("invalid inventory record")
            values = (
                date.fromisoformat(row["snapshot"]),
                label(row["location"]),
                label(row["sku"]),
                units,
            )
        except (ValueError, TypeError) as error:
            reject(db, "inventory", f"{digest}:{index}", error)
            continue
        db.execute(
            """INSERT INTO staging.inventory VALUES (%s,%s,%s,%s)
        ON CONFLICT (snapshot, location, sku) DO UPDATE SET units=excluded.units""",
            values,
        )


def load(db, url, content):
    with db.transaction():
        db.execute("SELECT pg_advisory_xact_lock(731590)")
        db.execute((ROOT / "sql/bootstrap.sql").read_text())
        cursor = db.execute("SELECT coalesce(max(seq),0) FROM raw.sales").fetchone()[0]
        with urlopen(f"{url}?after={cursor}", timeout=10) as response:
            events = json.load(response)
        for row in sorted(events, key=lambda r: r["seq"]):
            seq = row["seq"]
            if type(seq) is not int or seq != cursor + 1:
                raise ValueError("non-contiguous sales feed")
            cursor = seq
            db.execute("INSERT INTO raw.sales VALUES (%s,%s)", (seq, Jsonb(row)))
            try:
                values = sale(row)
            except (ValueError, TypeError, KeyError) as error:
                reject(db, "sales", seq, error)
                continue
            db.execute(
                """INSERT INTO staging.sales VALUES (%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT (line_id) DO UPDATE SET
                seq=excluded.seq, sold_on=excluded.sold_on, sku=excluded.sku,
                quantity=excluded.quantity, unit_cents=excluded.unit_cents, status=excluded.status""",
                values,
            )
        inventory(db, content)
        return len(events)
