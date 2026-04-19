# Dashboard Spec

Tai lieu nay chot dashboard spec de dung `Looker Studio` cho project.

## 1. Muc tieu

Dashboard phai tra loi duoc 3 nhom cau hoi:

1. Van hanh giao hang dang on hay xau di?
2. Hub / operational zone nao la diem nghen?
3. Ly do giao that bai va SLA breach den tu dau?

## 2. Data sources

Chi dung `mart_*`:

- `mart_dashboard_overview_daily`
- `mart_dashboard_zone_daily`
- `mart_dashboard_hub_daily`
- `mart_dashboard_failure_daily`
- `mart_order_intake_daily`

Ghi chu:

- Cac bang `mart_dashboard_*` duoc tao rieng de tranh loi `AVG(rate)` tren BI layer.
- Co the giu `mart_ops_daily`, `mart_hub_performance`, `mart_zone_performance`, `mart_failure_reason` cho phan tich ky thuat, nhung dashboard nen uu tien `mart_dashboard_*`.

## 3. Dashboard pages

### 3.1 Overview

Muc tieu:

- doc trong 10 giay la hieu van hanh tong quan

Charts:

- scorecard: `on_time_delivery_rate`
- scorecard: `first_attempt_success_rate`
- scorecard: `sla_breach_rate`
- scorecard: `rts_rate`
- scorecard: `avg_lead_time_hours`
- line chart: `on_time_delivery_rate by date`
- line chart: `order_volume by date`
- bar chart: `sla_breach_rate by operational_zone`
- stacked bar: `failure_reason mix`

Filters:

- date range
- service_type
- payment_type
- operational_zone

### 3.2 Hub Operations

Muc tieu:

- xem hub nao qua tai, dispatch cham, backlog cao

Charts:

- ranked bar: `backlog_end_of_day by hub`
- combo chart: `hub_load_ratio_avg` va `sla_breach_rate by hub`
- line chart: `avg_dispatch_delay_hours by date`
- heatmap/table: `hub x date` theo `backlog_end_of_day`
- optional bar: `backlog_aging_bucket`

Filters:

- date range
- hub_id
- service_type

### 3.3 Last-Mile Quality

Muc tieu:

- giai thich tai sao giao that bai

Charts:

- bar chart: `first_attempt_success_rate by operational_zone`
- stacked bar: `failed_attempts by failure_reason_code`
- heatmap: `operational_zone x failure_reason_code`
- bar chart: `retry_rate by operational_zone`
- table: `failure reason detail`

Filters:

- date range
- operational_zone
- address_type
- customer_available_window
- rain_intensity_local

### 3.4 Order Intake

Muc tieu:

- xem cau truc dau vao business va pressure len ops

Charts:

- line chart: `orders_created by day`
- stacked bar: `orders by seller_segment`
- bar chart: `cod_share by seller_segment`
- bar chart: `avg_declared_value by seller_segment`
- table: `top sellers by order volume`

Filters:

- date range
- seller_segment
- service_type

## 4. Design rules

- 1 chart chi nen tra loi 1 cau hoi business
- uu tien `scorecard`, `line`, `bar`, `stacked bar`, `heatmap`
- tranh pie chart tru khi chi co 2-3 nhom
- sort descending voi ranking chart
- them reference line neu co target
- mau sac phai nhat quan:
  - xanh: healthy
  - cam: warning
  - do: breach / xau

## 5. KPI dictionary toi thieu

- `on_time_delivery_rate`: ty le shipment giao dung SLA
- `first_attempt_success_rate`: ty le shipment giao thanh cong o lan dau
- `sla_breach_rate`: ty le shipment khong dat SLA
- `rts_rate`: ty le shipment tra ve nguoi gui
- `avg_lead_time_hours`: lead time trung binh tu tao don den outcome
- `backlog_end_of_day`: so shipment ton cuoi ngay tai hub

## 6. Deliverables can co trong repo

- screenshot moi page trong [dashboard/README.md](D:\GHN\dashboard\README.md)
- `insight-summary.md`
- report link view-only
- README cap nhat them dashboard link

## 7. Insight memo goi y

Memo nen gom:

1. 3 KPI tong quan quan trong nhat
2. 2 hub / zone xau nhat
3. 2 failure reasons lon nhat
4. 1-2 goi y van hanh duoc rut ra tu dashboard
