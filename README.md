# Automated E-Commerce Data Engineering Pipeline

A retailer receives corrected orders over HTTP and daily stock counts from
two sites. This project converts both feeds into a reconciled PostgreSQL
warehouse and seven CSV tables for Power BI. Everything runs in a Linux
Codespace or on a Linux Docker host. All records are synthetic.

**Default scenario** · 90 generated trading days plus legacy fixtures ·
2,471 events → 2,379 order lines · 1,230 paid orders · **$89,226.67** paid
revenue · 414 units on hand. The generator includes weekend peaks, delayed
orders, repeat deliveries, a refund correction and invalid source rows.

```mermaid
flowchart LR
    Sources[Sales API + inventory CSV] --> Load[Python validation]
    Load --> DB[(PostgreSQL 16)]
    DB --> Gate[SQL checks]
    Gate --> BI[Power BI extracts]
    Airflow[Airflow daily] --> Load
    Gate --> Audit[Audit history]
```

## Run in a browser

On GitHub select the branch containing this file. Check your Codespaces quota
before creating a machine. Choose **Code → Codespaces**, then create a Linux
Codespace on that branch. The dev container supplies Python 3.12, Docker and
Compose and runs setup automatically. Use the terminal at the repository root.
A local Linux alternative needs Python 3.12 with venv, Make, Docker Engine
and Compose v2. Run make setup once there. No Windows Docker installation
or public ports are required.

```bash
make setup    # optional if the dev container already completed setup
make check    # lint, formatting and disposable PostgreSQL test databases
make demo     # load and export
make demo     # expect zero new events and unchanged revenue
```

Open exports/summary.html locally for an offline sales summary. See the
[Power BI guide](powerbi/README.md) for the star model, theme, measures
and three-page layout. Download the CSVs from the Codespaces file explorer.
The HTML proof uses the same output files and runs independently of Power BI.

## Demonstrate an incremental load

```bash
HISTORY_DAYS=91 make demo
HISTORY_DAYS=91 make demo
docker compose exec warehouse psql -U postgres -d ecommerce -c 'SELECT * FROM audit.runs ORDER BY run_id DESC LIMIT 5'
docker compose exec warehouse psql -U postgres -d ecommerce -c 'TABLE audit.rejects'
```

Keep HISTORY_DAYS at least as high as the last successful run for this
volume, including when starting Airflow. The source is intentionally fixed
until you extend it. Shortening history fails safely. The regular test suite
always creates fresh databases. Changing the generator seed or prior events
requires an independent warehouse because delivery sequences are immutable.

## Airflow

```bash
make dag-test  # run all tasks once using Airflow's test command
make schedule  # start the daily scheduler
docker compose logs --tail 50 airflow
make down      # stop services, keep data
```

Use Python 3.12 on Linux for driver compatibility with the pinned Airflow
image. For example, after the 91-day exercise use HISTORY_DAYS=91 make dag-test
and HISTORY_DAYS=91 make schedule. Stop the scheduler before a standalone
test. The schedule runs at 03:00 UTC with catchup disabled and two retries
with exponential backoff. A failed check blocks publication. This small
single-user deployment uses a sequential executor and SQLite metadata.
No web server or workers are required. The DAG refreshes CSVs. Run
`python3 scripts/summary.py` after a scheduled export to update the HTML.
A stopped Codespace pauses scheduling. Stop it after a demonstration.

## Operations and review

- [Execution evidence and reconciliation queries](docs/verification.md)
- [Architecture, source contract and recovery](docs/architecture.md)
- [Column meanings and business assumptions](docs/data-dictionary.md)
- [SQL controls](sql/quality.sql) and [integration tests](tests/test_pipeline.py)
- [Airflow DAG](dags/store.py) and [pull request checks](.github/workflows/ci.yml)

Setup generates a local password in ignored .env. Keep it with the database
volume. Editing the file alone cannot rotate an initialized PostgreSQL role.
The demo uses the local database administrator for bootstrap and disposable
test databases. Do not expose it publicly. PostgreSQL binds to 127.0.0.1
on port 55432 by default. The memory limit for the warehouse is 512 MiB.
For a port override copy .env.example to .env before first setup and adjust
WAREHOUSE_PORT. Never commit credentials, runtime databases or local extracts.
