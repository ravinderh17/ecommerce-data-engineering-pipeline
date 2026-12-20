# Design and operational runbook

```mermaid
flowchart LR
  A[Seeded order changes] --> B[Loopback sales API]
  B --> C[raw.sales]
  D[Daily inventory CSV] --> E[audit.files]
  C --> F[staging.sales]
  E --> G[staging.inventory]
  C --> R[audit.rejects]
  E --> R
  F --> H[Sales and stock views]
  G --> H
  I[Product and customer master] --> H
  H --> J{Quality gate}
  J -->|Pass| K[Commit facts and checkpoints]
  J -->|Fail| L[Rollback and retry]
  K --> M[CSV extracts and Power BI]
```

## Load protocol

1. Build the reproducible source history locally. A temporary loopback REST
   endpoint returns sequences greater than the last committed raw sequence.
2. A PostgreSQL advisory transaction lock serializes writers. Sort by sequence
   and abort on a gap or feed regression. A new sequence may amend an old
   business date, so delayed sales need no fixed lookback. The staging line
   key collapses repeated business deliveries. Malformed business rows are
   quarantined and still advance the raw checkpoint. Correct with a new event.
3. Group stock snapshots by day. Skip known file digests and upsert on
   date, site and SKU. For this demonstration all sources fit in memory.
   Generating the source and checking its hashes scales with full history.
4. Populate dimension tables, verify nonempty facts, referential integrity,
   contiguous sequences and monetary totals, then commit the audit row
   with both source checkpoints. Views reflect corrections immediately.
5. Airflow rechecks the committed mart before export. A repeatable-read
   transaction gives all seven files the same database snapshot. Each file
   is replaced individually. Wait for the entire export to succeed before
   refreshing. Run one exporter at a time.

## Failure response

Inspect task logs first. A failed load rolls back its watermark. Repair the
source gap or schema error and rerun. For a failed export rerun the export
task after checking disk space and directory permissions. Query audit.rejects
to locate invalid source records. Preserve the volume and .env between runs.
If a port is occupied, set WAREHOUSE_PORT in .env and restart Compose.

The scheduler runs sequentially with independent SQLite metadata for a small
single-user machine. Production changes would include a separate metadata
server, least-privilege database roles, managed secrets, immutable partitioned
source storage, explicit schema migrations and external failure alerts.
