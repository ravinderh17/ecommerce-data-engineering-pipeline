# Automated E-Commerce Data Engineering Pipeline

A small store needs to reconcile corrected sales with daily stock snapshots.
This demo runs a Python HTTP fixture, ingests CSV inventory, loads PostgreSQL
and exports two reporting datasets. All input data is synthetic.

## Run in GitHub Codespaces

Select the branch containing this README on GitHub and choose **Code → Codespaces**.
Check your usage allowance before creating a machine. The development container
provides Python 3.12 and Docker in Linux. Setup runs automatically after creation.
No Windows Docker installation is required. Stop the Codespace when finished.

From the repository root in a Linux terminal with Python 3.12, venv, Make,
Docker Engine and Compose v2, run the same steps manually.

```sh
make setup
make check
make demo
make demo
make down
```

Setup creates an ignored virtual environment and generates a random local
database password in .env. Keep this file with the database volume. Changing
the password in the file alone will break access to an existing volume.
To change the loopback port before setup, copy .env.example to .env and
edit WAREHOUSE_PORT. Keep the port private. The local demo uses the database
administrator for schema setup and disposable test databases.

The first demo reads five events, the second reads zero. Both produce $37.50
in paid sales, 17 units of A and zero of B. Two invalid records remain available
for review. The database is capped at 512 MiB. Make down preserves the data volume.

## Data contract

- A temporary loopback API serves data/sales.json at GET /sales?after=N.
  Events start at 1 and must be contiguous. The highest committed raw sequence
  is the checkpoint. Updates carry a new sequence and replace the line's
  previous state. A refund or cancellation removes the entire line from paid
  revenue on its original sale date. Prices are integer US cents.
- Inventory files are fingerprinted by decoded content. New files upsert
  daily snapshots by date, location and SKU. For conflicting keys the last
  processed row wins. The current stock view selects the latest date per location and SKU.
- A transaction lock serializes loads. Invalid business rows go to audit.rejects
  with keys into raw.sales or audit.files. Invalid rows leave prior valid state
  in place. A broken header or feed gap rolls back both sources together.
  This approach assumes small complete batches and immutable event history.
- Tests use fresh random databases and drop them after each case. To inspect
  rejects after a demo run
  `docker compose exec warehouse psql -U postgres -d ecommerce -c 'TABLE audit.rejects'`.

## Power BI handoff

Import exports/daily_revenue.csv and exports/current_stock.csv with Get Data →
Text/CSV. Set sold_on and snapshot to Date and revenue_usd to Fixed decimal.
Chart revenue by sold_on and stock by SKU and location. Use a shared SKU
dimension for cross-filtering to avoid multiplying sales by location.
Regenerate extracts with make demo and refresh in Power BI.

This increment runs on demand. Airflow scheduling, a full dimensional model,
external source adapters and a verified Power BI report remain future work.
