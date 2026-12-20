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
	docker compose down

check: up
	.venv/bin/ruff check pipeline tests
	.venv/bin/ruff format --check pipeline tests
	$(PY) -m unittest discover -s tests -v

demo: up
	$(PY) -m pipeline.demo
