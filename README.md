# HCMC Last-Mile Delivery Analytics Pipeline

An end-to-end `analytics engineering` portfolio project for `last-mile delivery operations` in `Ho Chi Minh City`.

This repository simulates the workflow expected from an `Analytics Engineer Intern`:

- build and validate a realistic operational dataset
- clean and enrich event-level data with `Polars`
- model KPI marts with `SQL`
- publish marts to `BigQuery`
- visualize operational performance in `Looker Studio`

The project is intentionally positioned as a `warehouse-first logistics analytics` project, not an ML project.

## Why this project

The target use case is operational reporting for an express delivery company:

- tracking `on-time delivery`
- measuring `first-attempt success`
- monitoring `SLA breach`
- understanding `return-to-sender`
- identifying `hub backlog`
- breaking down `delivery failure reasons`

The dataset is:

- `public-inspired`
- `synthetic-localized`
- scoped to `HCMC only`
- built around real `ward-level` geography and synthetic `operational zones`

## Architecture

```mermaid
flowchart LR
  A["Config"] --> B["Synthetic Generator"]
  B --> C["data/raw"]
  C --> D["Polars Transform"]
  D --> E["data/processed"]
  E --> F["SQL Staging"]
  F --> G["SQL Marts"]
  G --> H["BigQuery"]
  H --> I["Looker Studio"]
  G --> J["Insight Memo"]
  B --> K["Validation"]
  D --> K
  F --> K
  G --> K
```

## Current scope

- `90 days` of synthetic operations
- `100,000` orders
- `100,000` shipments
- `700k+` tracking events
- `120k+` delivery attempts
- `14` operational zones
- `10` delivery hubs
- `250` drivers

## Repository structure

```text
.
|-- config/
|-- dashboard/
|-- data/
|-- docs/
|-- notebooks/
|-- scripts/
|-- sql/
|-- src/
|-- tests/
|-- Makefile
|-- pyproject.toml
`-- README.md
```

## Core components

### 1. Synthetic data generator

Located in [`src/generate/`](src/generate).

Generates:

- dimensions
- zone-day context
- orders
- shipments
- tracking events
- delivery attempts
- controlled dirty-data patterns

### 2. Transform layer

Located in [`src/transform/`](src/transform).

Handles:

- event cleaning
- deduplication
- derived shipment metrics
- processed parquet outputs

### 3. SQL modeling layer

Located in [`sql/`](sql).

Includes:

- staging models
- KPI marts
- QA assertions
- dashboard-ready summary marts

### 4. BI layer

Located in [`dashboard/`](dashboard).

Includes:

- KPI definitions
- insight memo
- Looker Studio setup notes
- exported CSVs for dashboard prototyping

## Main outputs

### Raw / processed fact tables

- `fct_orders`
- `fct_shipments`
- `fct_tracking_events`
- `fct_delivery_attempts`
- `fct_zone_day_context`

### Analytical marts

- `mart_order_intake_daily`
- `mart_ops_daily`
- `mart_hub_performance`
- `mart_zone_performance`
- `mart_failure_reason`

### Dashboard-ready marts

- `mart_dashboard_overview_daily`
- `mart_dashboard_zone_daily`
- `mart_dashboard_hub_daily`
- `mart_dashboard_failure_daily`

These `mart_dashboard_*` tables exist specifically to avoid incorrect BI-side aggregation such as naive `AVG(rate)` in Looker Studio.

## KPI coverage

Key metrics covered by the project:

- `on_time_delivery_rate`
- `first_attempt_success_rate`
- `sla_breach_rate`
- `retry_rate`
- `rts_rate`
- `cancelled_rate`
- `avg_lead_time_hours`
- `backlog_end_of_day`
- `failure_reason_mix`

See:

- [`dashboard/kpi-definitions.md`](dashboard/kpi-definitions.md)
- [`dashboard/insight-memo.md`](dashboard/insight-memo.md)

## Documentation map

Start here if you want the full design rationale:

- [`docs/README.md`](docs/README.md)
- [`docs/dataset-origin.md`](docs/dataset-origin.md)
- [`docs/schema-spec.md`](docs/schema-spec.md)
- [`docs/generation-rules.md`](docs/generation-rules.md)
- [`docs/project-architecture.md`](docs/project-architecture.md)
- [`docs/bigquery-setup.md`](docs/bigquery-setup.md)
- [`docs/dashboard-spec.md`](docs/dashboard-spec.md)
- [`docs/feature-backlog.md`](docs/feature-backlog.md)

## Quickstart

### 1. Install dependencies

```powershell
make init
```

### 2. Run the pipeline

```powershell
make phase2
make phase3
make phase4
make test
```

Or run everything:

```powershell
make all
```

## Export for dashboarding

Export dashboard-ready CSVs:

```powershell
uv run python -m scripts.export_to_csv --root .
```

Outputs are written to:

- [`dashboard/export_csv/`](dashboard/export_csv)

## BigQuery workflow

The project has already been structured for:

- `BigQuery` publishing
- `Looker Studio` consumption

Recommended BigQuery tables for dashboarding:

- `mart_dashboard_overview_daily`
- `mart_dashboard_zone_daily`
- `mart_dashboard_hub_daily`
- `mart_dashboard_failure_daily`
- `mart_order_intake_daily`

See:

- [`docs/bigquery-setup.md`](docs/bigquery-setup.md)
- [`docs/dashboard-spec.md`](docs/dashboard-spec.md)
- [`dashboard/looker-studio-setup.md`](dashboard/looker-studio-setup.md)

## Testing and quality

The repo uses:

- `pytest` for pipeline and KPI checks
- `ruff` for code quality
- SQL QA assertions for mart validation

Relevant commands:

```powershell
make test
make lint
make format-check
make typecheck
```

## Tech stack

- `Python`
- `Polars`
- `DuckDB`
- `SQL`
- `BigQuery`
- `Looker Studio`
- `PyYAML`
- `pytest`
- `ruff`
- `uv`

## Portfolio positioning

This project is best presented as:

> A logistics analytics engineering project that models HCMC last-mile delivery operations end-to-end, from synthetic event generation to BigQuery marts and BI reporting.

It is a strong fit for roles involving:

- operational analytics
- KPI reporting
- warehouse-first data modeling
- event-log cleaning
- business-facing dashboards

## Notes

- This is **not** real GHN data.
- This is **not** anonymized production data.
- This is a synthetic dataset designed for analytics engineering practice using public references and localized operational assumptions.
