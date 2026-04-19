# Schema Specification

## 1. Muc tieu schema

Schema nay duoc thiet ke cho bai toan `HCMC last-mile delivery analytics`, uu tien:

- de sinh du lieu synthetic co rang buoc
- de model hoa bang `staging -> marts`
- de tinh KPI van hanh bang SQL
- de clean event log bang `Polars` hoac `PySpark`

Schema chot o muc `analytics-ready raw model`, khong co tham vong mo phong toan bo he thong OMS/TMS/WMS.

### Ghi chu ve cau truc hanh chinh 2025

Tu 2025, TP.HCM thuc hien co cau truc lai hanh chinh:
- Tang quan/huyen bi giai the; TP truc tiep quan ly phuong/xã
- TP.HCM moi gom 113 phuong + 54 xa + 1 dac khu Con Dao

De phuc vu van hanh logistics (hub routing, SLA, traffic), project su dung **operational zone** — nhom cac phuong/xa co dac diem dia ly va van hanh tuong dong. Zone name giu gan ten quan/huyen cu de de lien ket lich su va giao tiep voi doi van hanh.

Nguon phuong/xa thuc te: `config/tphcm_operational_wards.csv`.

## 2. Naming conventions

- `dim_*`: bang tham chieu on dinh
- `fct_*`: bang giao dich hoac event
- `mart_*`: bang tong hop phuc vu dashboard
- ID dung dinh dang chuoi co gach noi, vi du `ORD-0000001`, `HUB-DEL-01`, `LOC-0001`
- timestamp dung `TIMESTAMP` voi timezone `Asia/Ho_Chi_Minh` (UTC+7)
- ngay dung `DATE`
- ty le luu o dang `FLOAT`
- so tien dung `NUMERIC(18,2)`

## 3. Grain cua tung bang

| Bang | Grain |
| --- | --- |
| `dim_location` | 1 dong / ward |
| `dim_hub` | 1 dong / hub |
| `dim_driver` | 1 dong / driver |
| `dim_seller` | 1 dong / seller |
| `dim_calendar` | 1 dong / date |
| `fct_zone_day_context` | 1 dong / date x operational_zone |
| `fct_orders` | 1 dong / order |
| `fct_shipments` | 1 dong / shipment |
| `fct_tracking_events` | 1 dong / tracking event |
| `fct_delivery_attempts` | 1 dong / delivery attempt |
| `mart_order_intake_daily` | 1 dong / order_date x operational_zone x seller_segment |
| `mart_ops_daily` | 1 dong / date x operational_zone x service_type |
| `mart_hub_performance` | 1 dong / date x hub |
| `mart_zone_performance` | 1 dong / date x operational_zone |
| `mart_failure_reason` | 1 dong / date x operational_zone x failure_reason |

## 4. Dimension tables

### 4.1 `dim_location`

Muc dich:

- cung cap danh muc dia ly TP.HCM cap phuong/xa
- la nguon chuan de map ward, operational zone

Cot de xuat:

| Cot | Kieu | Bat buoc | Ghi chu |
| --- | --- | --- | --- |
| `location_id` | STRING | yes | PK, vi du `LOC-0001` |
| `city_name` | STRING | yes | Luon la `Ho Chi Minh City` |
| `operational_zone` | STRING | yes | Zone van hanh (nhom phuong/xa), vi du `District 1`, `Binh Thanh` |
| `ward_code` | STRING | yes | Ma phuong/xa noi bo |
| `ward_name` | STRING | yes | Ten phuong/xa |
| `zone_type` | STRING | yes | `urban`, `inner_suburban`, `outer_suburban` |
| `traffic_zone` | STRING | yes | `high`, `medium`, `low` |
| `distance_to_center_km` | FLOAT | yes | Gia lap theo zone |
| `default_sla_tier` | STRING | yes | `tight`, `normal`, `relaxed` |

Khoa:

- PK: `location_id`

Rang buoc thiet ke:

- `ward_code` va `ward_name` phai duoc lay tu danh muc hanh chinh that cua `TP.HCM` (nguon: `config/tphcm_operational_wards.csv`).
- Khong sinh `ward_name` synthetic.
- Danh muc ward phai duoc dong bo theo cung mot nguon tham chieu cho toan bo repo.
- `operational_zone` la nhom phuong/xa co dac diem van hanh tuong dong, duoc doc tu `config/operational-zones.yaml`.

### 4.2 `dim_hub`

Muc dich:

- mo ta cac hub giao nhan va sort hub

Cot de xuat:

| Cot | Kieu | Bat buoc | Ghi chu |
| --- | --- | --- | --- |
| `hub_id` | STRING | yes | PK, vi du `HUB-DEL-01` hoac `HUB-SORT-01` |
| `hub_name` | STRING | yes | Ten hub |
| `hub_type` | STRING | yes | `sort_center`, `delivery_station` |
| `operational_zone` | STRING | yes | Zone dat hub |
| `location_id` | STRING | yes | FK -> `dim_location.location_id` |
| `daily_capacity_orders` | INT | yes | Cong suat ngay |
| `max_driver_load` | INT | yes | Tai moi driver trong ngay |
| `operating_start_hour` | INT | yes | Vi du `6` |
| `operating_end_hour` | INT | yes | Vi du `22` |
| `is_active` | BOOLEAN | yes | Co hoat dong hay khong |

Khoa:

- PK: `hub_id`
- FK: `location_id`

### 4.3 `dim_driver`

Muc dich:

- mo ta tai nguyen giao hang

Cot de xuat:

| Cot | Kieu | Bat buoc | Ghi chu |
| --- | --- | --- | --- |
| `driver_id` | STRING | yes | PK |
| `driver_name` | STRING | no | Ten synthetic |
| `home_hub_id` | STRING | yes | FK -> `dim_hub.hub_id` |
| `shift_type` | STRING | yes | `morning`, `full_day`, `swing` |
| `vehicle_type` | STRING | yes | `motorbike`, `van` |
| `experience_tier` | STRING | yes | `junior`, `mid`, `senior` |
| `active_from_date` | DATE | yes | Ngay bat dau hoat dong |
| `is_active` | BOOLEAN | yes | Trang thai |

Khoa:

- PK: `driver_id`
- FK: `home_hub_id`

### 4.4 `dim_seller`

Muc dich:

- tao su khac biet nguon order

Cot de xuat:

| Cot | Kieu | Bat buoc | Ghi chu |
| --- | --- | --- | --- |
| `seller_id` | STRING | yes | PK |
| `seller_name` | STRING | yes | Ten synthetic |
| `seller_segment` | STRING | yes | `marketplace`, `fashion`, `electronics`, `grocery`, `beauty` |
| `pickup_location_id` | STRING | yes | FK -> `dim_location.location_id` |
| `pickup_zone` | STRING | yes | Zone lay hang chinh |
| `avg_daily_orders` | INT | yes | Quy mo ban hang |
| `cod_share` | FLOAT | yes | Ty le COD |
| `fragile_share` | FLOAT | yes | Ty le hang de vo |
| `address_quality_baseline` | FLOAT | yes | Anh huong den order cua seller |

Khoa:

- PK: `seller_id`
- FK: `pickup_location_id`

Rang buoc thiet ke:

- Moi seller phai co `pickup_location_id` nam trong `TP.HCM`.
- Khong mo phong seller pickup ngoai `TP.HCM` trong phien ban hien tai.

### 4.5 `dim_calendar`

Muc dich:

- giu bien thoi gian, sale day, weekend, weather

Cot de xuat:

| Cot | Kieu | Bat buoc | Ghi chu |
| --- | --- | --- | --- |
| `date_key` | DATE | yes | PK |
| `day_of_week` | INT | yes | 1-7 |
| `is_weekend` | BOOLEAN | yes | Cuoi tuan |
| `is_holiday_proxy` | BOOLEAN | yes | Gia lap ngay nghi |
| `is_sale_day` | BOOLEAN | yes | Peak event day |
| `campaign_name` | STRING | no | `mid_month_sale`, `payday`, `flash_sale` |
| `rain_intensity` | STRING | yes | `none`, `light`, `moderate`, `heavy` |
| `traffic_index_city` | FLOAT | yes | Muc un tac toan thanh pho |
| `volume_multiplier` | FLOAT | yes | He so tang/ giam volume |

Khoa:

- PK: `date_key`

Ghi chu:

- `dim_calendar` chi luu bieu hien `city-day`.
- Bien dong cap `zone-day` duoc luu rieng trong `fct_zone_day_context`.

## 5. Fact tables

### 5.1 `fct_zone_day_context`

Grain:

- 1 dong / date x operational_zone

Cot de xuat:

| Cot | Kieu | Bat buoc | Ghi chu |
| --- | --- | --- | --- |
| `date_key` | DATE | yes | FK -> `dim_calendar.date_key` |
| `operational_zone` | STRING | yes | Zone duoc theo doi |
| `rain_intensity_local` | STRING | yes | Dieu chinh tu city-day |
| `traffic_index_zone` | FLOAT | yes | Muc un tac cap zone |
| `hub_stress_multiplier` | FLOAT | yes | Anh huong len hub giao khu vuc |
| `last_mile_risk_multiplier` | FLOAT | yes | He so lam xau ket qua giao |
| `zone_volume_multiplier` | FLOAT | yes | Dieu chinh volume theo zone-day |

Khoa:

- PK: (`date_key`, `operational_zone`)

### 5.2 `fct_orders`

Grain:

- 1 dong / order

Cot de xuat:

| Cot | Kieu | Bat buoc | Ghi chu |
| --- | --- | --- | --- |
| `order_id` | STRING | yes | PK |
| `seller_id` | STRING | yes | FK -> `dim_seller` |
| `order_created_at` | TIMESTAMP | yes | Thoi diem tao don |
| `promised_delivery_date` | DATE | yes | Ngay hen giao |
| `service_type` | STRING | yes | `same_day`, `next_day`, `standard` |
| `payment_type` | STRING | yes | `COD`, `prepaid` |
| `cod_amount` | NUMERIC(18,2) | no | Co gia tri khi COD |
| `declared_value` | NUMERIC(18,2) | yes | Gia tri don |
| `weight_gram` | INT | yes | Trong luong |
| `parcel_size` | STRING | yes | `S`, `M`, `L` |
| `is_fragile` | BOOLEAN | yes | Hang de vo |
| `delivery_location_id` | STRING | yes | FK -> `dim_location` |
| `delivery_zone` | STRING | yes | Denormalized for convenience |
| `address_type` | STRING | yes | `apartment`, `townhouse`, `office`, `shop_house`, `boarding_house` |
| `address_quality_score` | FLOAT | yes | 0-1 |
| `hem_score` | INT | yes | 0-5 |
| `building_restriction_flag` | BOOLEAN | yes | Chung cu/van phong han che |
| `customer_available_window` | STRING | yes | `morning`, `afternoon`, `evening`, `flexible` |
| `order_date` | DATE | yes | Partitions / joins |

Khoa:

- PK: `order_id`
- FK: `seller_id`, `delivery_location_id`

### 5.3 `fct_shipments`

Grain:

- 1 dong / shipment

Cot de xuat:

| Cot | Kieu | Bat buoc | Ghi chu |
| --- | --- | --- | --- |
| `shipment_id` | STRING | yes | PK |
| `order_id` | STRING | yes | FK -> `fct_orders` |
| `pickup_hub_id` | STRING | yes | Hub tiep nhan ban dau |
| `delivery_hub_id` | STRING | yes | Hub giao cuoi |
| `assigned_driver_id` | STRING | no | Driver giao cuoi, co the gan muon |
| `shipment_status` | STRING | yes | Trang thai summary |
| `final_outcome` | STRING | yes | `delivered`, `rts`, `cancelled` |
| `sla_commit_hours` | INT | yes | Gio cam ket |
| `pickup_time` | TIMESTAMP | no | Scan lay hang |
| `first_hub_in_time` | TIMESTAMP | no | Nhap hub dau |
| `delivery_hub_in_time` | TIMESTAMP | no | Nhap hub giao |
| `first_out_for_delivery_time` | TIMESTAMP | no | Lan dau di giao |
| `delivered_time` | TIMESTAMP | no | Thoi diem giao thanh cong |
| `returned_time` | TIMESTAMP | no | Thoi diem hoan |
| `cancelled_time` | TIMESTAMP | no | Thoi diem huy |
| `cancellation_stage` | STRING | no | `pre_pickup`, `post_pickup`, `in_transit` |
| `cancellation_reason_code` | STRING | no | Ma ly do huy |
| `attempt_count` | INT | yes | So lan thu giao |
| `is_first_attempt_success` | BOOLEAN | yes | KPI co ban |
| `is_sla_breached` | BOOLEAN | yes | Vi pham SLA hay khong |
| `lead_time_hours` | FLOAT | no | Tu tao don den ket qua cuoi |
| `hub_load_ratio_at_dispatch` | FLOAT | yes | Tai hub luc dua di giao |
| `rain_intensity_at_last_mile` | STRING | yes | Snapshot khi giao |
| `shipment_date` | DATE | yes | Ngay tao shipment |

Khoa:

- PK: `shipment_id`
- FK: `order_id`, `pickup_hub_id`, `delivery_hub_id`, `assigned_driver_id`

### 5.4 `fct_tracking_events`

Grain:

- 1 dong / tracking event

Cot de xuat:

| Cot | Kieu | Bat buoc | Ghi chu |
| --- | --- | --- | --- |
| `event_id` | STRING | yes | PK |
| `shipment_id` | STRING | yes | FK -> `fct_shipments` |
| `event_time` | TIMESTAMP | yes | Thoi diem su kien xay ra |
| `ingested_at` | TIMESTAMP | yes | Thoi diem vao he thong |
| `event_code` | STRING | yes | Ma event chuan |
| `event_group` | STRING | yes | `pickup`, `hub`, `delivery`, `return` |
| `event_desc` | STRING | yes | Mo ta event |
| `hub_id` | STRING | no | Hub lien quan |
| `driver_id` | STRING | no | Driver lien quan |
| `attempt_no` | INT | no | Neu la event giao hang |
| `failure_reason_code` | STRING | no | Ma fail |
| `failure_reason_detail` | STRING | no | Text detail |
| `is_system_generated` | BOOLEAN | yes | Hay do user/scan |
| `is_duplicate_injected` | BOOLEAN | yes | Flag noise synthetic |
| `source_sequence_no` | INT | yes | Thu tu event trong shipment |
| `event_date` | DATE | yes | Partition key |

Khoa:

- PK: `event_id`
- FK: `shipment_id`, `hub_id`, `driver_id`

### 5.5 `fct_delivery_attempts`

Grain:

- 1 dong / delivery attempt

Cot de xuat:

| Cot | Kieu | Bat buoc | Ghi chu |
| --- | --- | --- | --- |
| `attempt_id` | STRING | yes | PK |
| `shipment_id` | STRING | yes | FK -> `fct_shipments` |
| `attempt_no` | INT | yes | 1, 2, 3 |
| `driver_id` | STRING | yes | FK -> `dim_driver` |
| `hub_id` | STRING | yes | FK -> `dim_hub` |
| `attempt_start_time` | TIMESTAMP | yes | Xuat phat giao |
| `attempt_end_time` | TIMESTAMP | no | Ket thuc attempt |
| `attempt_result` | STRING | yes | `success`, `failed` |
| `failure_reason_code` | STRING | no | Co gia tri neu fail |
| `failure_reason_group` | STRING | no | `customer`, `address`, `operations`, `external` |
| `cash_collected_amount` | NUMERIC(18,2) | no | COD thuc thu |
| `driver_load_at_attempt` | INT | yes | So don driver dang mang |
| `weather_snapshot` | STRING | yes | Muc mua luc attempt |
| `attempt_date` | DATE | yes | Partition key |

Khoa:

- PK: `attempt_id`
- FK: `shipment_id`, `driver_id`, `hub_id`

## 6. Event codes chuan

Tap event code toi thieu:

| Event code | Y nghia |
| --- | --- |
| `ORDER_CREATED` | Don duoc tao |
| `PICKUP_SUCCESS` | Lay hang thanh cong |
| `PICKUP_DELAYED` | Cham lay hang |
| `ARRIVED_SORT_HUB` | Den sort hub |
| `DEPARTED_SORT_HUB` | Roi sort hub |
| `ARRIVED_DELIVERY_HUB` | Den delivery hub |
| `DELAYED_AT_HUB` | Ton dong tai hub |
| `OUT_FOR_DELIVERY` | Dang di giao |
| `DELIVERY_FAILED` | Giao that bai |
| `DELIVERED` | Giao thanh cong |
| `RETURN_INITIATED` | Bat dau hoan |
| `RETURNED_TO_SELLER` | Hoan thanh cong |
| `CANCELLED_BY_CUSTOMER` | Don bi huy boi khach |
| `CANCELLED_BY_SELLER` | Don bi huy boi shop |
| `CANCELLED_IN_TRANSIT` | Don bi huy sau khi da vao luong van hanh |

## 7. Failure reason codes

| Code | Group |
| --- | --- |
| `customer_unreachable` | `customer` |
| `customer_rescheduled` | `customer` |
| `customer_refused` | `customer` |
| `incorrect_address` | `address` |
| `address_not_found` | `address` |
| `insufficient_cod_cash` | `customer` |
| `bad_weather` | `external` |
| `hub_overcapacity` | `operations` |
| `damaged_parcel` | `operations` |

## 8. Cancellation reason codes

| Code | Ghi chu |
| --- | --- |
| `customer_cancelled` | Khach chu dong huy |
| `seller_unavailable` | Shop het hang / khong xuat hang |
| `ops_cancellation` | Huy do loi van hanh |
| `damaged_before_dispatch` | Huy do hang hong truoc luc giao |

## 9. Quan he bang

```mermaid
flowchart LR
  CAL["dim_calendar"] --> ORD["fct_orders"]
  CAL --> CTX["fct_zone_day_context"]
  LOC["dim_location"] --> ORD
  SELL["dim_seller"] --> ORD
  LOC --> HUB["dim_hub"]
  HUB --> DRV["dim_driver"]
  CTX --> SHP["fct_shipments"]
  ORD --> SHP["fct_shipments"]
  HUB --> SHP
  DRV --> SHP
  SHP --> EVT["fct_tracking_events"]
  HUB --> EVT
  DRV --> EVT
  SHP --> ATT["fct_delivery_attempts"]
  HUB --> ATT
  DRV --> ATT
```

## 10. Derived marts

### 10.1 `mart_order_intake_daily`

Date semantics:

- `date_key = order_created_at::date`

Keys:

- `date_key`
- `operational_zone`
- `seller_segment`

Metrics:

- `orders_created`
- `cod_share`
- `avg_declared_value`
- `avg_address_quality_score`

### 10.2 `mart_ops_daily`

Date semantics:

- `date_key = coalesce(delivered_time, returned_time, cancelled_time)::date`
- Chi dung cho shipment da co `final_outcome`

Keys:

- `date_key`
- `operational_zone`
- `service_type`

Metrics:

- `shipments_created`
- `shipments_completed`
- `on_time_delivery_rate`
- `sla_breach_rate`
- `avg_lead_time_hours`
- `retry_rate`
- `rts_rate`

Ghi chu:

- `shipments_created` duoc tinh theo `shipment_date = date_key`, khong phai `order_created_at`.
- Metric `orders_created` duoc dua sang `mart_order_intake_daily` de tranh tron nghia ngay.

### 10.3 `mart_hub_performance`

Date semantics:

- `date_key = event_date` cua hub events va delivery attempts lien quan den hub
- Day la `hub operations date`

Keys:

- `date_key`
- `hub_id`

Metrics:

- `inbound_shipments`
- `outbound_shipments`
- `hub_load_ratio_avg`
- `backlog_end_of_day`
- `backlog_aging_avg_hours`
- `sla_breach_rate`
- `avg_dispatch_delay_hours`

### 10.4 `mart_zone_performance`

Date semantics:

- `date_key = coalesce(first_out_for_delivery_time, delivered_time, returned_time)::date`
- Day la `last-mile operations date` cua zone
- Shipments `cancelled` truoc pickup khong duoc dua vao mart nay

Keys:

- `date_key`
- `operational_zone`

Metrics:

- `delivered_shipments`
- `first_attempt_success_rate`
- `avg_attempt_count`
- `customer_failure_rate`
- `address_failure_rate`
- `weather_failure_rate`

### 10.5 `mart_failure_reason`

Date semantics:

- `date_key = attempt_start_time::date`
- Day la ngay phat sinh failure attempt

Keys:

- `date_key`
- `operational_zone`
- `failure_reason_code`

Metrics:

- `failed_attempt_count`
- `affected_shipment_count`
- `share_of_failures`

## 11. Kiem tra schema truoc khi code

Schema duoc xem la on neu:

- moi KPI muc tieu deu suy ra duoc tu `fct_shipments` va `fct_delivery_attempts`
- event lifecycle co the tai tao tu `fct_tracking_events`
- zone, hub, service type deu co du dimension de cat dashboard
- dirty data co cho de danh dau bang cac flag, khong lam mat kha nang clean
- shipments `cancelled` co event path hop le va khong bi tron voi `rts`
