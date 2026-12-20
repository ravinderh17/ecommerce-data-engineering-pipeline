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
