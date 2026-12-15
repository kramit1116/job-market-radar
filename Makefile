.PHONY: install lint type test check
.PHONY: demo e2e ingest
install:
	pip install -e '.[dev]'
lint:
	ruff check src tests
type:
	mypy
test:
	pytest -q
check: lint type test
web-check:
	cd web && npm ci && npx tsc --noEmit && npx vitest run
e2e:
	cd web && npx playwright test
demo:
	docker compose up -d --build
	docker compose --profile demo run --rm demo-data
	@echo "open http://127.0.0.1:3000 (synthetic demo data)"
ingest:
	RADAR_DSN=postgresql://postgres:dev@localhost:5432/radar python -m radar.snapshot_cli --config kaggle/snapshot/config.json --out data/snapshot
	RADAR_DSN=postgresql://postgres:dev@localhost:5432/radar python -m radar.cli load-snapshot data/snapshot
