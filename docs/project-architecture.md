# Project Architecture

## 1. Muc tieu repo

Repo nay duoc to chuc de chay duoc toan bo luong cong viec:

- thiet ke va sinh du lieu synthetic
- clean va chuan hoa raw data
- model hoa bang SQL thanh marts
- validate chat luong du lieu
- xuat dashboard assets va insight notes

Kien truc uu tien tinh don gian, de demo, va de doc trong portfolio.

## 2. Kien truc logic

```mermaid
flowchart LR
  A["Config"] --> B["Synthetic Generator"]
  B --> C["data/raw"]
  C --> D["Polars Cleaning / Enrichment"]
  D --> E["data/processed"]
  E --> F["SQL Staging Models"]
  F --> G["SQL Mart Models"]
  G --> H["Dashboard / Looker / Sheets"]
  G --> I["Insights Notes"]
  B --> J["Validation Checks"]
  D --> J
  F --> J
  G --> J
```

## 3. Repo structure de xuat

```text
D:\GHN
|-- README.md
|-- docs/
|   |-- README.md
|   |-- dataset-origin.md
|   |-- synthetic-core-logic.md
|   |-- schema-spec.md
|   |-- generation-rules.md
|   `-- project-architecture.md
|-- config/
|   |-- dataset.default.yaml
|   |-- operational-zones.yaml
|   |-- tphcm_operational_wards.csv
|   `-- hub-routing.yaml
|-- data/
|   |-- raw/
|   |-- processed/
|   `-- export/
|-- src/
|   |-- generate/
|   |-- transform/
|   |-- validate/
|   `-- utils/
|-- sql/
|   |-- staging/
|   |-- marts/
|   `-- qa/
|-- notebooks/
|-- dashboard/
|-- tests/
|-- pyproject.toml
`-- Makefile
```

## 4. Trach nhiem tung khu vuc

### 4.1 `config/`

Chua cac tham so co the thay doi ma khong sua code:

- seed
- so ngay
- so order
- ty le COD
- danh sach operational zone
- mapping operational zone -> hub
- peak day config
- duong dan hoac metadata cho nguon ward tham chieu that

### 4.2 `data/raw/`

Luu output raw do generator sinh ra:

- `dim_location.parquet`
- `dim_hub.parquet`
- `dim_driver.parquet`
- `dim_seller.parquet`
- `dim_calendar.parquet`
- `fct_zone_day_context.parquet`
- `fct_orders.parquet`
- `fct_shipments.parquet`
- `fct_tracking_events.parquet`
- `fct_delivery_attempts.parquet`

Khong sua tay trong thu muc nay.

### 4.3 `data/processed/`

Chua du lieu da lam sach hoac bo sung:

- normalized events
- deduplicated events
- shipment status rebuilt from event stream
- feature tables trung gian

### 4.4 `src/generate/`

Code sinh du lieu:

- build dimensions
- build zone-day context
- allocate volumes
- generate orders
- generate shipments
- generate events
- inject dirty data

Nen tach thanh cac module nho, tranh 1 file generator qua dai.

### 4.5 `src/transform/`

Code `Polars` hoac `PySpark` de:

- clean raw data
- deduplicate events
- derive lead time, retry count, SLA breach
- xuat bang processed

### 4.6 `src/validate/`

Code check data quality:

- row count
- null key check
- foreign key style checks
- event ordering checks
- KPI range checks
- cancellation path checks

### 4.7 `sql/staging/`

SQL de chuan hoa raw/processed ve dang de model:

- rename cot
- cast data type
- standardize enums
- isolate business logic nho

### 4.8 `sql/marts/`

SQL tong hop KPI:

- mart theo ngay (order intake, ops daily)
- mart theo hub
- mart theo operational zone
- mart theo failure reason

### 4.9 `sql/qa/`

SQL assertions:

- delivered shipment khong co `delivered_time` null
- attempt count hop le
- event sequence khong am thoi gian

### 4.10 `dashboard/`

Luu:

- file mo ta KPI
- screenshot dashboard
- mapping metric -> business question

### 4.11 `notebooks/`

Chi dung cho:

- quick exploration
- one-off analysis
- chart draft

Khong dung notebook lam pipeline chinh.

## 5. Pipeline chuan de xuat

1. Chay generator -> tao raw parquet.
2. Chay validation level 1 tren raw.
3. Chay transform Polars -> processed parquet.
4. Chay validation level 2 tren processed.
5. Load vao DuckDB/Postgres/BigQuery.
6. Chay `sql/staging`.
7. Chay `sql/marts`.
8. Chay `sql/qa`.
9. Build dashboard va viet insight summary.

## 6. Cong nghe de xuat

Core stack:

- `Python`
- `Polars`
- `PyYAML`
- `DuckDB`

Optional:

- `dbt-core` neu muon SQL modeling nghiem tuc hon
- `PySpark` neu muon them ban mo rong, nhung khong can cho portfolio co scope nay
- `Looker Studio` hoac `Google Sheets`

## 7. Nguyen tac thiet ke code

- Generator phai `config-driven`.
- Moi bang co 1 module sinh ro rang.
- Khong tron logic business voi logic IO.
- Validation la first-class citizen, khong de ve sau.
- Raw data phai co the tai tao bang mot lenh.

## 8. Deliverables toi thieu

Repo duoc xem la "hoan chinh" khi co:

- docs thiet ke
- generator chay duoc
- raw dataset parquet
- transform layer
- SQL marts
- dashboard screenshot
- 1 ban insight note `5-7` y chinh

## 9. Giai doan thuc hien

### Phase 1

- docs
- config
- generator dimensions + zone-day context + orders + shipments

### Phase 2

- tracking events
- dirty data injection
- validation checks

### Phase 3

- transform layer
- SQL staging / marts / QA

### Phase 4

- dashboard
- README portfolio
- insight memo
