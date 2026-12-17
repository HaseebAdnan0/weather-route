.PHONY: install api web lint tests

PY := $(shell [ -d backend/.venv/Scripts ] && echo .venv/Scripts/python || echo .venv/bin/python)

install:
	cd backend && python -m venv .venv
	cd backend && $(PY) -m pip install -r requirements-dev.txt
	cd frontend && npm ci

api:
	cd backend && $(PY) manage.py runserver

web:
	cd frontend && npm run dev

lint:
	cd backend && $(PY) -m black --check . && $(PY) -m isort --check-only . && $(PY) -m flake8 . && $(PY) -m mypy .
	cd frontend && npm run lint && npx tsc -b

tests:
	cd backend && $(PY) -m pytest
	cd frontend && npm test
