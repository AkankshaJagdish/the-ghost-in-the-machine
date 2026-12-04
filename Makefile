.PHONY: setup lint test build scan up
PY ?= python3

setup:
	$(PY) -m venv .venv && .venv/bin/pip install -r backend/requirements-dev.txt
	cd frontend && npm install

lint:
	@if [ -d backend/app ] && command -v ruff >/dev/null 2>&1; then ruff check backend scripts; else $(PY) -m compileall -q backend/app scripts; fi
	@if [ -f frontend/package.json ]; then cd frontend && npm run lint; fi

test:
	$(PY) -m pytest scripts
	@if [ -n "$$(find backend/tests -name 'test_*.py' 2>/dev/null)" ]; then $(PY) -m pytest backend/tests; fi
	@if [ -f frontend/package.json ]; then cd frontend && npm test; fi

scan:
	$(PY) scripts/scan_secrets.py

build:
	$(PY) -m compileall -q backend/app
	@if [ -f frontend/package.json ]; then cd frontend && npm run build; fi

up:
	docker compose up --build
