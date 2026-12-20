from datetime import datetime, timedelta, timezone
from airflow import DAG
from airflow.operators.python import PythonOperator
from pipeline.jobs import ingest, validate, export

with DAG(
    "store_daily",
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    schedule="0 3 * * *",
    catchup=False,
    max_active_runs=1,
    is_paused_upon_creation=False,
    default_args={
        "retries": 2,
        "retry_delay": timedelta(minutes=2),
        "retry_exponential_backoff": True,
        "execution_timeout": timedelta(minutes=15),
    },
) as dag:
    build = PythonOperator(task_id="ingest_and_transform", python_callable=ingest)
    quality = PythonOperator(task_id="reconcile", python_callable=validate)
    publish = PythonOperator(task_id="export_bi", python_callable=export)
    build >> quality >> publish
