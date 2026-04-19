# Feature Backlog

Tai lieu nay chot backlog improve cho current project theo huong:

- fit tot hon voi JD `Analytics Engineer Intern`
- de dong goi thanh portfolio
- co them mot so diem show-off ma khong lech khoi bai toan analytics engineering

## 1. Cach doc backlog

Phan loai theo 3 muc:

- `Must-have`: can co de project trinh bay duoc nhu mot bai AE end-to-end
- `Nice-to-have`: tang do chat va do tin cay
- `Show-off`: bonus de tao khac biet khi demo / apply

Effort quy uoc:

- `S`: 0.5-1 ngay
- `M`: 1-2 ngay
- `L`: 2-4 ngay

## 2. Current State

Nhung gi repo da co:

- generator `raw` cho dimensions, orders, shipments, events, attempts
- transform bang `Polars`
- `SQL staging + marts + QA`
- export CSV cho dashboard
- du lieu da duoc dua len `BigQuery`
- docs cho dataset, schema, generation rules, architecture, dashboard spec

Nhung gi chua dong goi xong:

- README / docs chua co insight memo thuc te
- chua co `Looker Studio` report link va screenshots
- validator chua enforce day du KPI acceptance ranges o processed / mart layer
- mot so KPI / summary layer chua toi uu cho BI aggregation

## 3. Must-have

### 3.1 KPI Acceptance Validator

Muc tieu:

- khong de dataset drift ma van pass validate

Can lam:

- enforce range cho:
  - `sla_breach_rate`
  - `first_attempt_success_rate`
  - `rts_rate`
  - `cancelled_rate`
- them checks o `processed` va neu can o `mart` layer
- fail pipeline neu KPI vuot range docs

Gia tri:

- rat dung chat analytics engineering
- giup repo dang tin hon

Effort: `S`

### 3.2 Dashboard-ready Summary Layer

Muc tieu:

- tranh de `Looker Studio` tu aggregate rate sai

Can lam:

- tao them summary views / tables cho dashboard:
  - `v_dashboard_overview_daily`
  - `v_dashboard_zone_summary`
  - `v_dashboard_hub_summary`
  - `v_dashboard_failure_mix`
- chot grain va metric logic ro rang
- cap nhat `dashboard-spec.md` neu can

Gia tri:

- giam loi BI
- recruiter thay ban hieu serving layer cho dashboard

Effort: `M`

### 3.3 Looker Studio Report

Muc tieu:

- co deliverable BI thuc te dung nhu JD

Can lam:

- tao report theo [dashboard-spec.md](D:\GHN\docs\dashboard-spec.md)
- co 4 pages:
  - `Overview`
  - `Hub Operations`
  - `Last-Mile Quality`
  - `Order Intake`
- luu screenshots vao [dashboard/README.md](D:\GHN\dashboard\README.md)
- add report link vao [README.md](D:\GHN\README.md)

Gia tri:

- day la deliverable recruiter nhin thay ngay

Effort: `M`

### 3.4 Insight Memo

Muc tieu:

- bien dashboard thanh business story

Can lam:

- them `dashboard/insight-summary.md`
- viet 5-7 insight ngan:
  - KPI tong quan
  - top zone / hub xau nhat
  - top failure reasons
  - 1-2 de xuat van hanh

Gia tri:

- project khong con chi la code
- rat hop phan `professional reports`

Effort: `S`

## 4. Nice-to-have

### 4.1 BigQuery Load Automation

Muc tieu:

- tu current repo co the publish cloud bang 1 lenh

Can lam:

- them script `scripts/load_to_bigquery.ps1`
- tham so:
  - `ProjectId`
  - `Dataset`
  - `Location`
- load 5 mart tables
- query smoke test sau khi load

Gia tri:

- repo giong production workflow hon

Effort: `S`

### 4.2 Metric Dictionary

Muc tieu:

- ghi ro business definition cua KPI

Can lam:

- them `docs/metric-dictionary.md`
- mo ta:
  - cong thuc
  - grain
  - truong hop loai tru
  - bang nguon

Gia tri:

- tang chat luong docs
- rat hop voi BI / analytics project

Effort: `S`

### 4.3 Data Contract / Schema Contract Checks

Muc tieu:

- khoa schema va key expectations

Can lam:

- uniqueness checks
- null-key checks
- dtype checks cho cot chinh
- event sequence assertions

Gia tri:

- AE mindset ro hon

Effort: `M`

### 4.4 README Portfolio Polish

Muc tieu:

- README nhin la thay ngay bai toan, stack, output, link dashboard

Can lam:

- them `Architecture`, `KPI`, `Dashboard`, `Results`
- chen screenshots
- them `BigQuery` va `Looker Studio` links

Gia tri:

- tang kha nang apply rat nhieu

Effort: `S`

## 5. Show-off

### 5.1 Ops Copilot Q&A

Muc tieu:

- hoi dap KPI bang ngon ngu tu nhien tu `BigQuery marts`

Can lam:

- gioi han schema cho `mart_*`
- cho phep hoi:
  - zone nao breach cao nhat
  - failure reason nao tang
  - hub nao dispatch cham nhat
- output text + table ngan

Huong implement:

- `Streamlit` + `BigQuery` + LLM API

Gia tri:

- bonus layer rat de show-off
- nhung van gan bai toan analytics

Effort: `M`

### 5.2 Insight Generator

Muc tieu:

- tu dong viet `daily/weekly ops summary`

Can lam:

- doc tu `mart_*`
- tao summary:
  - KPI chinh
  - zone / hub xau nhat
  - failure reason lon nhat
  - 1-2 operational takeaways

Gia tri:

- business-facing hon

Effort: `M`

### 5.3 Scenario Analysis

Muc tieu:

- thu nghiem what-if tren volume / weather / hub capacity

Can lam:

- cho phep thay doi:
  - `volume_multiplier`
  - `rain_intensity`
  - `hub capacity`
  - `COD share`
- compare KPI output giua baseline va scenario

Gia tri:

- kha an tuong neu demo tot
- nhung khong phai core requirement

Effort: `L`

## 6. Khuyen nghi thu tu lam

Neu deadline gan, di theo thu tu nay:

1. `KPI Acceptance Validator`
2. `Dashboard-ready Summary Layer`
3. `Looker Studio Report`
4. `Insight Memo`
5. `README Portfolio Polish`

Neu con them 1-2 ngay:

6. `BigQuery Load Automation`
7. `Metric Dictionary`

Neu con them thoi gian de show-off:

8. `Ops Copilot Q&A`
9. `Insight Generator`

## 7. Recommended MVP Finish Line

Project duoc xem la "apply-ready" khi co:

- pipeline chay duoc end-to-end
- validation chot duoc KPI acceptance
- `BigQuery` co 5 mart tables
- `Looker Studio` co it nhat 1 report 4 pages
- `insight-summary.md`
- README co:
  - repo overview
  - architecture
  - KPI list
  - dashboard screenshots
  - dashboard link

## 8. Recommended Stretch Finish Line

Project duoc xem la "show-off ready" khi ngoai MVP con co:

- 1 AI bonus layer
- 1 script publish BigQuery bang 1 lenh
- 1 metric dictionary / data contract docs
