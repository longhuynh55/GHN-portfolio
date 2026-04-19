# BigQuery Setup

Tai lieu nay chot luong dua `mart_*` len `BigQuery` de phuc vu `Looker Studio`.

## 1. Muc tieu

Chi dua `mart tables` len BigQuery:

- `mart_order_intake_daily`
- `mart_dashboard_overview_daily`
- `mart_dashboard_zone_daily`
- `mart_dashboard_hub_daily`
- `mart_dashboard_failure_daily`

Khong can dua toan bo `raw` len cloud de portfolio nay van gon va de kiem soat chi phi.

## 2. Cach setup don gian nhat

Cong cu su dung:

- `gcloud` de auth va chon project
- `bq` de tao dataset va load tables

Vi du flow:

```powershell
gcloud init
gcloud auth login
gcloud config set project your-project-id
gcloud auth application-default login
```

Neu muon dung `BigQuery sandbox`, co the bat dau tu do truoc khi can billing.

## 3. Tao dataset

Khuyen nghi dat location gan VN:

```powershell
bq --location=asia-southeast1 mk -d ^
  --description "GHN synthetic marts for portfolio" ^
  your-project-id:ghn_demo
```

Ten dataset goi y:

- `ghn_demo`
- `ghn_last_mile`

## 4. Nguon du lieu de load

Thu tu chuan:

1. `make phase2`
2. `make phase3`
3. `make phase4`
4. export `mart_*` ra CSV hoac Parquet
5. `bq load` vao BigQuery

Neu project da co script export, uu tien export `Parquet`.

## 5. Load bang vao BigQuery

### 5.1 Tu Parquet

```powershell
bq --location=asia-southeast1 load ^
  --replace ^
  --source_format=PARQUET ^
  your-project-id:ghn_demo.mart_ops_daily ^
  .\data\export\mart_ops_daily.parquet
```

### 5.2 Tu CSV

```powershell
bq --location=asia-southeast1 load ^
  --replace ^
  --autodetect ^
  --source_format=CSV ^
  your-project-id:ghn_demo.mart_ops_daily ^
  .\data\export\mart_ops_daily.csv
```

Lap lai cho cac mart con lai.

## 6. Query smoke test

```powershell
bq query --use_legacy_sql=false "
SELECT *
FROM \`your-project-id.ghn_demo.mart_ops_daily\`
ORDER BY date_key DESC
LIMIT 10
"
```

Nen test it nhat:

- row count
- date range
- cac KPI chinh co null hay khong

## 7. Nguon cho Looker Studio

Sau khi load xong, su dung `BigQuery connector` trong `Looker Studio`.

Connector nen tro truc tiep vao:

- table mart
- view
- hoac custom query nho

Khong nen cho chart query truc tiep vao raw tables.

## 8. Naming convention de de demo

Project:

- `your-project-id`

Dataset:

- `ghn_demo`

Tables:

- `mart_order_intake_daily`
- `mart_dashboard_overview_daily`
- `mart_dashboard_zone_daily`
- `mart_dashboard_hub_daily`
- `mart_dashboard_failure_daily`

## 9. Checklist truoc khi public link

- KPI trong marts khop docs
- dashboard dung `mart_*`, khong query raw
- screenshot duoc luu trong [dashboard/README.md](D:\GHN\dashboard\README.md)
- README co link repo va link report
