# Makefile for the expense-simple monorepo (apps/api + apps/web)

# Declare phony targets to avoid conflicts with files of the same name
.PHONY: install up down prod local test test-api test-web e2e precommit migrate migration seed clean

# Google Cloud credentials (AI_PROVIDER=vertex) join the dev stack once `gcloud auth
# application-default login` has saved them; see docker-compose-dev.gcloud.yaml.
GCLOUD_ADC := $(HOME)/.config/gcloud/application_default_credentials.json
DEV := docker compose -f docker-compose-dev.yaml $(if $(wildcard $(GCLOUD_ADC)),-f docker-compose-dev.gcloud.yaml)
PROD := docker compose -f docker-compose.yaml
API_TEST_IMAGE := expense-simple-api-test

# First run: create .env from the template (then replace the REPLACE_ values).
.env:
	cp .env.example .env

# Poetry asks the system keyring for credentials, which hangs with no output in a headless
# shell (no unlocked keyring). The api only pulls from public PyPI, so use the null backend.
install:
	cd apps/api && PYTHON_KEYRING_BACKEND=keyring.backends.null.Keyring poetry install
	cd apps/web && npm ci
	pre-commit install

up: .env
	$(DEV) up --renew-anon-volumes --build

prod: .env
	$(PROD) up --build

# Native api against the dev postgres (`$(DEV) up -d postgres` first).
local: .env
	cd apps/api/src && poetry run uvicorn main:app --host 0.0.0.0 --port 8080 --reload

down:
	$(PROD) down
	$(DEV) down --remove-orphans

test: test-api test-web

# Build the test image and run pytest against the dev postgres service.
# - Uses Dockerfile.run_test, which installs dev dependencies and copies the full project.
# - The suite creates and migrates its own expenses_test database; the dev database is untouched.
# - Mounts apps/api/reports to persist the JUnit report and the HTML coverage report.
test-api: .env
	$(DEV) up -d --wait postgres
	docker build apps/api -f apps/api/Dockerfile.run_test -t $(API_TEST_IMAGE)
	docker run --rm --network expense-simple-dev_default --env-file .env -e POSTGRES_HOST=postgres \
		-e POSTGRES_PORT=5432 -v "$(CURDIR)/apps/api/reports:/app/reports" $(API_TEST_IMAGE)

test-web:
	cd apps/web && npm run test

# Playwright smoke tests against the running dev stack (`make up` in another terminal).
# Rebuilds the demo account first, so every run starts from the same numbers.
e2e:
	$(DEV) exec api python cli.py seed-demo --reset
	cd apps/web && npm run e2e

precommit:
	pre-commit run --all-files

migrate:
	$(DEV) exec api alembic -c /alembic.ini upgrade head

# make migration m="add budgets table"
migration:
	@test -n "$(m)" || (echo 'usage: make migration m="add budgets table"' && exit 1)
	$(DEV) exec api alembic -c /alembic.ini revision --autogenerate -m "$(m)"

# The demo account (demo@expenses.local) with six months of Argentine spending in the dev
# database. Safe to re-run. `make seed reset=1` deletes the demo account first.
seed:
	$(DEV) exec api python cli.py seed-demo $(if $(reset),--reset,)

# Stop both stacks and drop their database volumes.
clean:
	$(PROD) down -v --remove-orphans || true
	$(DEV) down -v --remove-orphans || true
