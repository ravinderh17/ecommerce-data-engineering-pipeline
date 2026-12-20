.PHONY: setup up down check demo
PY = .venv/bin/python

setup:
	python3 -m venv .venv
	$(PY) -m pip install -q -r requirements.txt
	$(PY) -m pip check
	@umask 077; grep -q '^WAREHOUSE_PASSWORD=' .env 2>/dev/null || $(PY) -c "import secrets; print('WAREHOUSE_PASSWORD=' + secrets.token_hex(32))" >> .env
	@chmod 600 .env

up:
	docker compose config --quiet
	docker compose up -d --wait --wait-timeout 90

down:
	docker compose --profile schedule down

check: up
	.venv/bin/ruff check pipeline tests dags scripts
	.venv/bin/ruff format --check pipeline tests dags scripts
	$(PY) -m unittest discover -s tests -v

demo: up
	$(PY) -m pipeline.demo

export AIRFLOW_UID := $(shell id -u)
.PHONY: runtime dag-test schedule
runtime:
	mkdir -p exports airflow-home .drivers
	$(PY) -m pip install --upgrade --no-deps -q --target .drivers psycopg==3.2.9 psycopg-binary==3.2.9

dag-test: up runtime
	docker compose run --rm airflow bash -ec 'airflow db migrate && airflow dags test store_daily 2026-04-03'

schedule: up runtime
	docker compose --profile schedule up -d

.PHONY: doctor status logs bundle
doctor:
	$(PY) -c "import sys, psycopg; assert sys.version_info[:2] == (3,12), 'Use Python 3.12'"
	docker info --format 'Engine {{.ServerVersion}}'
	docker compose version
	docker compose --profile schedule config --quiet
	docker compose up --help | grep -q -- --wait-timeout

status:
	docker compose --profile schedule ps -a
	docker compose exec -T warehouse psql -U postgres -d ecommerce -c 'SELECT * FROM audit.runs ORDER BY run_id DESC LIMIT 5'

logs:
	docker compose logs --tail 50 airflow

bundle:
	$(PY) scripts/powerbi.py
