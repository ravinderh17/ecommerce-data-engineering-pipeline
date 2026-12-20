import json
import unittest
from uuid import uuid4
from decimal import Decimal

from psycopg import sql
from pipeline.load import ROOT, connect, load
from pipeline.source import sales_api

EVENTS = json.loads((ROOT / "data/sales.json").read_text())
CSV = (ROOT / "data/inventory.csv").read_text()


class WarehouseTest(unittest.TestCase):
    def setUp(self):
        name = "test_" + uuid4().hex
        admin = connect()
        self.addCleanup(admin.close)
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        self.addCleanup(
            admin.execute, sql.SQL("DROP DATABASE {}").format(sql.Identifier(name))
        )
        self.db = connect(name)
        self.addCleanup(self.db.close)

    def ingest(self, events=EVENTS, content=CSV):
        with sales_api(events) as url:
            return load(self.db, url, content)

    def scalar(self, query):
        return self.db.execute(query).fetchone()[0]

    def test_replay_and_rejects(self):
        self.assertEqual(self.ingest(), 5)
        self.assertEqual(self.ingest(), 0)
        self.assertEqual(self.scalar("SELECT count(*) FROM audit.files"), 1)
        self.assertEqual(self.scalar("SELECT count(*) FROM audit.rejects"), 2)
        self.assertEqual(self.scalar("SELECT count(*) FROM staging.sales"), 3)
        self.assertEqual(
            self.scalar("SELECT sum(revenue_usd) FROM analytics.daily_revenue"),
            Decimal("37.50"),
        )
        self.assertEqual(
            self.scalar("SELECT sum(units) FROM analytics.current_stock"), 17
        )

    def test_refund(self):
        self.ingest(EVENTS[:2])
        self.assertEqual(
            self.scalar("SELECT sum(revenue_usd) FROM analytics.daily_revenue"), 33
        )
        self.assertEqual(self.ingest(EVENTS[:3]), 1)
        self.assertEqual(
            self.scalar("SELECT sum(revenue_usd) FROM analytics.daily_revenue"), 25
        )

    def test_rollback_and_recovery(self):
        self.ingest(EVENTS[:1])
        with self.assertRaisesRegex(ValueError, "header"):
            self.ingest(EVENTS, "wrong,columns")
        self.assertEqual(self.scalar("SELECT max(seq) FROM raw.sales"), 1)
        self.assertEqual(self.ingest(), 4)

    def test_gap(self):
        self.ingest(EVENTS[:1])
        with self.assertRaisesRegex(ValueError, "non-contiguous"):
            self.ingest(EVENTS[2:])
        self.assertEqual(self.scalar("SELECT max(seq) FROM raw.sales"), 1)

    def test_increment_and_late_orders(self):
        from pipeline.jobs import refresh
        from pipeline.generate import generate

        first = refresh(self.db, 1)
        second = refresh(self.db, 2)
        self.assertEqual(second[1], second[0] - first[0])
        self.assertGreater(second[1], 0)
        self.assertEqual(self.scalar("SELECT count(*) FROM analytics.inventory"), 35)
        self.assertEqual(self.scalar("SELECT count(*) FROM audit.files"), 3)
        self.assertTrue(
            self.scalar(
                f"SELECT EXISTS(SELECT FROM staging.sales WHERE seq>{first[0]} AND sold_on<'2026-01-03')"
            )
        )
        self.assertEqual(refresh(self.db, None), (second[0], 0, *second[2:]))
        self.assertEqual(generate(2)[0][: first[0]], generate(1)[0])
        with self.assertRaisesRegex(ValueError, "regressed"):
            refresh(self.db, 1)
        self.assertEqual(self.scalar("SELECT count(*) FROM audit.runs"), 3)

    def test_quality_failure_rolls_back(self):
        from pipeline.jobs import refresh
        from unittest.mock import patch
        from psycopg.errors import RaiseException

        self.ingest()
        with (
            patch("pipeline.jobs.PRODUCTS", []),
            self.assertRaisesRegex(RaiseException, "Missing dimension"),
        ):
            refresh(self.db, 2)
        self.assertEqual(self.scalar("SELECT max(seq) FROM raw.sales"), 5)
        refresh(self.db, 2)
        self.assertEqual(self.scalar("SELECT count(*) FROM analytics.inventory"), 35)

    def test_portfolio_totals(self):
        from pipeline.jobs import refresh

        self.assertEqual(refresh(self.db), (2471, 2471, 2379, Decimal("89226.67")))
        self.assertEqual(self.scalar("SELECT count(*) FROM analytics.inventory"), 1443)
        self.assertEqual(self.scalar("SELECT count(*) FROM audit.rejects"), 2)

    def test_exports(self):
        import csv
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from contextlib import nullcontext
        from pipeline.jobs import refresh, export

        result = refresh(self.db, 3)
        with (
            TemporaryDirectory() as folder,
            patch.dict("os.environ", EXPORT_DIR=folder),
            patch("pipeline.jobs.connect", return_value=nullcontext(self.db)),
        ):
            export()
            self.assertEqual(len(list(Path(folder).glob("*.csv"))), 7)
            with (Path(folder) / "daily_revenue.csv").open() as stream:
                total = sum(
                    Decimal(row["revenue_usd"]) for row in csv.DictReader(stream)
                )
            self.assertEqual(total, result[3])
            from scripts import powerbi
            from zipfile import ZipFile
            import zlib
            import base64
            import re

            with patch.object(powerbi, "OUT", Path(folder)):
                powerbi.build()
            with ZipFile(Path(folder) / "Store.zip") as bundle:
                model = json.loads(bundle.read("Store.SemanticModel/model.bim"))[
                    "model"
                ]
                rows = {}
                for table in model["tables"]:
                    expression = table["partitions"][0]["source"]["expression"][1]
                    encoded = re.search(r'Binary.FromText\("([^"]+)"', expression)[1]
                    source = zlib.decompress(base64.b64decode(encoded), -15)
                    name = table["name"]
                    self.assertEqual(
                        source, (Path(folder) / f"{name}.csv").read_bytes()
                    )
                    rows[name] = list(csv.DictReader(source.decode().splitlines()))
                self.assertEqual(len(model["relationships"]), 6)
                for rel in model["relationships"]:
                    dim = rows[rel["toTable"]]
                    keys = {r[rel["toColumn"]] for r in dim}
                    self.assertEqual(len(dim), len(keys))
                    self.assertTrue(
                        all(
                            r[rel["fromColumn"]] in keys for r in rows[rel["fromTable"]]
                        )
                    )
                self.assertEqual(
                    sum(p.endswith("/visual.json") for p in bundle.namelist()), 21
                )
