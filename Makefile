UV ?= uv
UV_CACHE_DIR ?= .uv-cache
UV_PYTHON_INSTALL_DIR ?= .uv-python

# ── Run helper ──────────────────────────────────────────────
run = UV_CACHE_DIR=$(UV_CACHE_DIR) UV_PYTHON_INSTALL_DIR=$(UV_PYTHON_INSTALL_DIR) $(UV) run

# ── Phase 1: Setup ──────────────────────────────────────────
.PHONY: init
init:
	$(run) uv sync --extra dev

# ── Phase 2: Generate synthetic data ────────────────────────
.PHONY: generate
generate:
	$(run) python -m src.generate.main --root .

.PHONY: validate
validate:
	$(run) python -m src.validate.main --root .

# generate + validate trong 1 lenh
.PHONY: phase2
phase2: generate validate
	@echo "Phase 2 done: raw data + validation."

# ── Phase 3: Transform ─────────────────────────────────────
.PHONY: transform
transform:
	$(run) python -m src.transform.main --root .

.PHONY: validate2
validate2:
	$(run) python -m src.validate.main --root . --level processed

.PHONY: phase3
phase3: transform validate2
	@echo "Phase 3 done: processed data + validation."

# ── Phase 4: SQL ───────────────────────────────────────────
.PHONY: sql-staging
sql-staging:
	$(run) python -m src.sql_runner --layer staging

.PHONY: sql-marts
sql-marts:
	$(run) python -m src.sql_runner --layer marts

.PHONY: sql-qa
sql-qa:
	$(run) python -m src.sql_runner --layer qa

.PHONY: phase4
phase4: sql-staging sql-marts sql-qa
	@echo "Phase 4 done: staging + marts + qa."

# ── Phase 5: Tests ──────────────────────────────────────────
.PHONY: test
test:
	$(run) pytest

# ── Code quality ─────────────────────────────────────────────
.PHONY: lint
lint:
	$(run) ruff check src/ tests/ scripts/

.PHONY: format
format:
	$(run) ruff format src/ tests/ scripts/

.PHONY: format-check
format-check:
	$(run) ruff format --check src/ tests/ scripts/

.PHONY: typecheck
typecheck:
	$(run) ty check src/

# ── Dashboard export ─────────────────────────────────────────
.PHONY: export-csv
export-csv:
	$(run) python -m scripts.export_to_csv --root .
	@echo "CSV exported to dashboard/export_csv/"

# ── Full pipeline ───────────────────────────────────────────
.PHONY: all
all: phase2 phase3 phase4 test
	@echo "Full pipeline complete."

# ── Clean ───────────────────────────────────────────────────
.PHONY: clean
clean:
	rm -rf data/raw/*.parquet data/processed/*.parquet

.PHONY: help
help:
	@echo "Setup:"
	@echo "  init           Install dependencies"
	@echo ""
	@echo "Phase 2 — Generate:"
	@echo "  generate       Run synthetic data generator"
	@echo "  validate       Validate raw outputs"
	@echo "  phase2         generate + validate"
	@echo ""
	@echo "Phase 3 — Transform:"
	@echo "  transform      Run Polars cleaning / enrichment"
	@echo "  validate2      Validate processed outputs"
	@echo "  phase3         transform + validate2"
	@echo ""
	@echo "Phase 4 — SQL:"
	@echo "  sql-staging    Run staging SQL models"
	@echo "  sql-marts      Run mart SQL models"
	@echo "  sql-qa         Run QA SQL assertions"
	@echo "  phase4         sql-staging + sql-marts + sql-qa"
	@echo ""
	@echo "Phase 5 — Tests:"
	@echo "  test           Run pytest suite"
	@echo ""
	@echo "Dashboard:"
	@echo "  export-csv     Export mart data to CSV for Looker Studio"
	@echo ""
	@echo "Code quality:"
	@echo "  lint           Run ruff linter"
	@echo "  format         Run ruff formatter"
	@echo "  format-check   Check formatting without changes"
	@echo "  typecheck      Run ty type checker"
	@echo ""
	@echo "Full pipeline:"
	@echo "  all            phase2 + phase3 + phase4 + test"
	@echo "  clean          Remove generated parquet files"
