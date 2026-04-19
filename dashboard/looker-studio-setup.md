# Looker Studio Setup Guide

## Buoc 1: Export CSV

```bash
make export-csv
```

Ket qua: 11 file CSV trong `dashboard/export_csv/`.

## Buoc 2: Upload vao Google Sheets

1. Mo [Google Sheets](https://sheets.new)
2. Tao 1 spreadsheet moi, dat ten "GHN Delivery Analytics"
3. Moi file CSV -> tao 1 tab rieng:
   - `daily_trend` (94 rows) — time series
   - `zone_heatmap` (14 rows) — SLA by zone
   - `hub_summary` (10 rows) — hub performance
   - `kpi_summary` (5 rows) — KPI cards
   - `failure_distribution` (9 rows) — pie chart
   - `weather_impact` (56 rows) — weather vs SLA
   - `mart_ops_daily` (3801 rows) — chi tiet
   - `mart_zone_performance` (1274 rows) — chi tiet
   - `mart_hub_performance` (910 rows) — chi tiet
   - `mart_order_intake_daily` (6287 rows) — chi tiet
   - `mart_failure_reason` (9373 rows) — chi tiet

**Cach nhanh:** File -> Import -> Upload -> Insert new sheet cho tung file.

## Buoc 3: Tao Looker Studio Dashboard

1. Mo [Looker Studio](https://lookerstudio.google.com)
2. **Blank Report** -> Add data -> **Google Sheets**
3. Chon spreadsheet "GHN Delivery Analytics"
4. Check "All sheets" -> Add

## Buoc 4: Build Charts

### Chart 1: KPI Scorecards (dung kpi_summary)
- Them 5 **Scorecard** charts, moi chart bind voi metric `value_pct`
- Filter tung metric bang `metric` dimension
- Hien target trong tooltip

### Chart 2: Daily Trend (dung daily_trend)
- **Time series line chart**
- Dimension: `date_key`
- Metrics: `on_time_rate_pct`, `sla_breach_pct`
- Right axis: `total_shipments` (bar)

### Chart 3: Zone Heatmap (dung zone_heatmap)
- **Bar chart** hoac **Table with heatmap**
- Dimension: `operational_zone`
- Metric: `first_attempt_pct`, sort descending

### Chart 4: Failure Pie (dung failure_distribution)
- **Pie/Donut chart**
- Dimension: `failure_reason_code`
- Metric: `total_failures`

### Chart 5: Hub Performance (dung hub_summary)
- **Bar chart**
- Dimension: `hub_id`
- Metrics: `total_inbound`, `total_outbound` (grouped)

### Chart 6: Weather Impact (dung weather_impact)
- **Grouped bar chart**
- Dimension: `weather_condition`
- Metric: `sla_breach_pct`

## Chart Layout goi y

```
+--------------------------------------------------+
|  KPI Cards: OTD | SLA | FAS | RTS | Retry        |
+--------------------------------------------------+
|  Daily Trend (line)        |  Zone Heatmap (bar)  |
|                            |                       |
+----------------------------+-----------------------+
|  Failure Pie               |  Weather Impact (bar) |
|                            |                       |
+----------------------------+-----------------------+
|  Hub Performance (bar) - full width               |
+--------------------------------------------------+
```

## Luu y
- Looker Studio free cho Google account
- Data refresh: khi update CSV trong Sheets, Looker auto-refresh (co the can manual refresh)
- Share dashboard bang link (goc phai -> Share)
