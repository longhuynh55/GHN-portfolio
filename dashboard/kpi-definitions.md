# KPI Definitions — HCMC Last-Mile Delivery Dashboard

## Metric Definitions

| KPI | Cong thuc | Muc tieu |
|---|---|---|
| On-Time Delivery Rate | % delivered shipments WHERE lead_time_hours <= sla_commit_hours | 82-92% |
| First Attempt Success Rate | % delivered shipments WHERE attempt_count = 1 | 75-88% |
| Average Lead Time | AVG(lead_time_hours) cho non-cancelled shipments | 12-36 hours |
| Retry Rate | % shipments co > 1 delivery attempt | 10-22% |
| Return to Sender Rate | % shipments WHERE final_outcome = 'rts' | 4-8% |
| SLA Breach Rate | % non-cancelled shipments WHERE is_sla_breached = true | 8-18% |
| Hub Backlog Aging | AVG time from hub_arrival to dispatch | 2-12 hours |
| Failure Reason Mix | Phan bo failure_reason_code theo group (customer/address/ops/external) | customer 40-55%, address 15-25%, ops 5-10%, external 5-10% |

## Metric → Business Question Mapping

| Metric | Cau hoi business |
|---|---|
| On-Time Delivery Rate | Khach hang nhan hang dung hen bao nhieu %? |
| First Attempt Success Rate | Tai xe giao thanh cong lan dau bao nhieu %? Co can toi uu khung gio? |
| Average Lead Time | Tu tao don den giao hang mat bao lau? Co zone nao cham bat thuong? |
| Retry Rate | Co bao nhieu don phai giao lai? Chi phi van hanh tang bao nhieu? |
| RTS Rate | Ty le hoan don cao o zone nao? Nguyen nhan chinh la gi? |
| SLA Breach Rate | Vi pham cam ket giao hang tap trung o dau? Hub nao zone nao? |
| Hub Backlog Aging | Hub nao dang bi tắc nghẽn? Can tang capacity khi nao? |
| Failure Reason Mix | Nguyen nhan fail chinh la do khach hang, dia chi, hay van hanh? |

## Dashboard Slicing Dimensions

- **Thoi gian**: date_key (daily), is_weekend, is_sale_day, campaign_name
- **Dia ly**: operational_zone, zone_type (urban/inner_suburban/outer_suburban), traffic_zone
- **Van hanh**: hub_id, driver_id, service_type (same_day/next_day/standard)
- **San pham**: seller_segment, parcel_size, payment_type (COD/prepaid)
- **Moi truong**: rain_intensity, traffic_index

## Recommended Charts

1. **Daily Trend**: On-time rate va SLA breach rate theo ngay (line chart)
2. **Zone Heatmap**: SLA breach rate theo zone (bar chart hoac heatmap)
3. **Failure Pie**: Failure reason distribution (pie/donut chart)
4. **Hub Load**: Hub load ratio va backlog theo hub (bar chart)
5. **COD vs Prepaid**: Delivery success rate theo payment type (grouped bar)
6. **Weather Impact**: SLA breach rate theo rain_intensity (bar chart)
7. **Service Type Mix**: Order volume va success rate theo service_type (stacked bar)
