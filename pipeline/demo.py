import json
from pipeline.load import ROOT, connect, load
from pipeline.source import sales_api


def run():
    events = json.loads((ROOT / "data/sales.json").read_text())
    with sales_api(events) as url, connect() as db:
        count = load(db, url, (ROOT / "data/inventory.csv").read_text())
        print(f"New sales events: {count}")
        output = ROOT / "exports"
        output.mkdir(exist_ok=True)
        for view in ("daily_revenue", "current_stock"):
            with db.cursor() as cur, (output / f"{view}.csv").open("wb") as target:
                with cur.copy(
                    f"COPY (SELECT * FROM analytics.{view} ORDER BY 1,2) TO STDOUT WITH CSV HEADER"
                ) as stream:
                    for block in stream:
                        target.write(block)
        print((output / "daily_revenue.csv").read_text())


if __name__ == "__main__":
    run()
