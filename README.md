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

## First run in GitHub Codespaces

1. While PR #1 is open select **feature/project-foundation** on GitHub.
   Check your Codespaces allowance, then choose **Code → Codespaces → Create
   codespace** on that branch. Use a Linux x64 machine. No local Windows
   Docker installation is needed. Wait for setup to finish.
2. In the browser terminal at the repository root run the commands below,
   one at a time. The devcontainer creates the virtual environment and verifies
   Docker. If setup was interrupted, rerun `make setup` then `make doctor`.
   A Linux host with Python 3.12, venv, Make, Docker and Compose v2 can use
   the same setup commands.
3. In an existing Codespace created before these changes, update the branch
   first. Rebuild only if necessary. A container rebuild may discard the
   nested Docker volume. Download any reports you need first.

```bash
make doctor
make up
make check
make demo
make status
make bundle
```

**make up** starts PostgreSQL and waits for health. **make check** runs
linting and isolated tests. **make demo** starts PostgreSQL if needed,
ingests sales and inventory, cleans and transforms both in one transaction,
runs quality checks and exports CSVs and HTML. **make status** shows services
and recent successful refreshes after the first load. **make bundle** packages
the latest completed export. Do not run it during a refresh.

In Explorer expand **exports**. Right-click **summary.html → Download** and
open it in a browser. Download **Store.zip** the same way for the portable
[Power BI project](powerbi/README.md) and seven CSVs. The archive contains
a snapshot. Regenerate it after an update. No port forwarding is required.

## Demonstrate incremental loading

```bash
make demo
HISTORY_DAYS=91 make demo
make demo
make status
make bundle
```

After the initial load expect zero new events, then 28, then zero. Revenue
should move from $89,226.67 to $90,197.43. Each successful load remembers
its history length. Extend to 92 and beyond with the same syntax. The daily
scheduler polls the configured synthetic history. It will not invent a new
day on its own. Never shorten a feed or change earlier events on a live volume.
For a pre-upgrade database already beyond 90 days, specify the last history
length explicitly once. To inspect rejected rows run

```bash
docker compose exec -T warehouse psql -U postgres -d ecommerce -c 'TABLE audit.rejects'
```

## Schedule and monitor

```bash
make dag-test
make schedule
make logs
make status
make down
```

Run the Airflow test before starting the scheduler. Allow time for the first
image pull and scheduler startup. Repeat **make logs** and look for store_daily
with state=success. A successful audit entry covers the warehouse transaction.
Confirm export success separately in Airflow logs. Each run refreshes the HTML
and CSVs. Use **make bundle** after success for a new archive.

The single-user scheduler runs at 03:00 UTC with catchup disabled and two
retries with exponential backoff. It uses a sequential executor and SQLite
metadata with no web UI. Avoid concurrent manual runs and scheduled exports.
Use **make down** to stop services while retaining the database volume, then
stop the Codespace in GitHub to end compute usage. Reopen the same Codespace
and run **make schedule** to resume or **make demo** for one manual refresh.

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
