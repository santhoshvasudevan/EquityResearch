SHELL := /bin/bash
PYTHON ?= $(CURDIR)/.venv/bin/python
PIP ?= $(CURDIR)/.venv/bin/pip
BACKEND_DIR := backend
FRONTEND_DIR := frontend
BACKEND_PORT ?= 8171
FRONTEND_PORT ?= 5179

.PHONY: dev postgres db-up db-wait install migrate backend frontend refresh refresh-full refresh-metrics refresh-metrics-small refresh-metric-symbol refresh-prices refresh-news refresh-constituents provider-status test stop clean

dev: postgres install migrate
	./scripts/dev.sh

postgres:
	docker compose up -d postgres

db-up: postgres

db-wait:
	for i in {1..30}; do docker exec fintrack_market_intel_postgres pg_isready -U fintrack_market_intel_user -d fintrack_market_intel && exit 0; sleep 1; done; exit 1

install:
	test -x .venv/bin/python || python3 -m venv .venv
	$(PIP) install -r requirements.txt
	cd $(FRONTEND_DIR) && npm install

migrate:
	cd $(BACKEND_DIR) && $(PYTHON) manage.py migrate

backend:
	cd $(BACKEND_DIR) && $(PYTHON) manage.py runserver marketintel.localhost:$(BACKEND_PORT)

frontend:
	cd $(FRONTEND_DIR) && npm run dev -- --host marketintel-ui.localhost --port $(FRONTEND_PORT)

refresh:
	$(MAKE) db-up
	$(MAKE) db-wait
	$(MAKE) migrate
	cd $(BACKEND_DIR) && $(PYTHON) manage.py seed_markets
	cd $(BACKEND_DIR) && $(PYTHON) manage.py refresh_sp500_constituents --provider auto
	cd $(BACKEND_DIR) && $(PYTHON) manage.py refresh_sp500_metrics --provider fmp --missing-only --limit 50

refresh-full:
	cd $(BACKEND_DIR) && $(PYTHON) manage.py refresh_market_intel --provider auto --missing-only

refresh-metrics:
	cd $(BACKEND_DIR) && $(PYTHON) manage.py refresh_sp500_metrics --provider fmp --missing-only --limit 50

refresh-metrics-small:
	cd $(BACKEND_DIR) && $(PYTHON) manage.py refresh_sp500_metrics --provider fmp --missing-only --limit 10

refresh-metric-symbol:
	cd $(BACKEND_DIR) && $(PYTHON) manage.py refresh_sp500_metrics --symbol AAPL --provider fmp

refresh-prices:
	cd $(BACKEND_DIR) && $(PYTHON) manage.py refresh_price_history --index SP500 --years 3 --provider auto --missing-only --limit 25

refresh-news:
	cd $(BACKEND_DIR) && $(PYTHON) manage.py refresh_news --index SP500 --provider auto --limit 25

refresh-constituents:
	cd $(BACKEND_DIR) && $(PYTHON) manage.py refresh_sp500_constituents --provider auto

provider-status:
	cd $(BACKEND_DIR) && $(PYTHON) manage.py shell -c "from marketdata.services import provider_status; import json; print(json.dumps(provider_status(), default=str, indent=2))"

test:
	cd $(BACKEND_DIR) && $(PYTHON) manage.py test
	cd $(FRONTEND_DIR) && npm test

stop:
	docker compose stop

clean:
	docker compose down
