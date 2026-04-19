# Generation Rules

## 1. Muc tieu

Tai lieu nay chot rule sinh du lieu cu the de generator co the duoc viet mot cach xac dinh, lap lai duoc, va de test.

Generator phai tao ra bo du lieu:

- co volume hop ly theo ngay va operational zone
- co quan he nhan qua co ban giua weather, COD, address quality, hub load, va ket qua giao hang
- co mot luong nho dirty data co chu dich

## 2. Quy mo mac dinh

Scope de xuat:

- `90` ngay du lieu
- `100000` orders
- `10` delivery hubs
- `2` sort hubs
- `250` drivers
- `30` sellers
- `14` operational zones

Khoang dao dong chap nhan:

- orders: `80000-150000`
- tracking events: `3x-8x` so shipment
- delivery attempts: `1.1x-2.0x` so shipment

## 3. Seed va tinh lap lai

- Moi lan sinh du lieu phai dung `seed` co the cau hinh.
- Cung `seed + config` phai cho ra cung ket qua.
- Seed mac dinh: `20260417`

## 4. Rule sinh dimensions

### 4.1 `dim_calendar`

- Tao 90 ngay lien tiep.
- `is_weekend = true` vao Thu Bay va Chu Nhat.
- `is_sale_day = true` cho 4-6 ngay trong ky, uu tien giua thang va cuoi thang.
- `campaign_name`:
  - `payday` quanh ngay 25-28
  - `mid_month_sale` quanh ngay 14-16
  - `flash_sale` cho 1-2 ngay dot xuat
- `rain_intensity`:
  - `none`: 40%
  - `light`: 30%
  - `moderate`: 20%
  - `heavy`: 10%
- Neu `is_sale_day = true`, `volume_multiplier` tang `1.15-1.45`.
- Neu `rain_intensity = heavy`, tang `traffic_index_city` them `0.15-0.30`.

### 4.2 `dim_location`

- Chon 14 operational zones tu `config/operational-zones.yaml`.
- Ward phai duoc trich tu danh muc hanh chinh that cua `TP.HCM` (`config/tphcm_operational_wards.csv`).
- Khong tao `ward_name` synthetic.
- Moi zone chi duoc su dung cac ward co that thuoc zone do trong nguon tham chieu.
- `District 1`, `District 3`, `District 5`, `District 10`, `Binh Thanh`, `Phu Nhuan`:
  - `zone_type = urban`
  - `traffic_zone` thuong la `high`
- `Nha Be`, `Hoc Mon`, `Cu Chi`:
  - `zone_type = outer_suburban`
  - `default_sla_tier = relaxed`
- `Thu Duc`, `Binh Tan`, `District 12`, `Go Vap`, `Tan Binh`:
  - `zone_type = inner_suburban`
- `distance_to_center_km` doc tu `config/operational-zones.yaml`. Gia tri tu `2` (District 1) den `30` (Cu Chi).
- `rain_risk_multiplier` va `zone_traffic_multiplier` doc tu `config/operational-zones.yaml`, dung de tinh `fct_zone_day_context`.

### 4.3 `dim_hub`

- Tao `2` sort hubs va `8-10` delivery hubs.
- Moi delivery hub phuc vu `1-3` operational zones.
- Routing map phai duoc doc tu file config rieng, khong hard-code trong code generator.
- Neu `pickup_hub_id == delivery_hub_id` (cung zone hoac cung hub phuc vu), shipment bo qua sort hub. Doc rule tu `same_hub_skip_sort` trong `config/hub-routing.yaml`.
- Cong suat hub:
  - hub nho: `150-250` orders/ngay
  - hub vua: `250-400`
  - hub lon: `400-600`

Source of truth bat buoc:

- `config/hub-routing.yaml`

Noi dung toi thieu cua routing config:

- `pickup_hub_by_seller_zone`
- `delivery_hub_by_delivery_zone`
- `sort_hub_by_delivery_hub`
- `zones_served_by_delivery_hub`

### 4.4 `dim_driver`

- Moi delivery hub co `15-35` drivers.
- `motorbike` chiem `90-95%`.
- `experience_tier`:
  - `junior`: 25%
  - `mid`: 50%
  - `senior`: 25%

### 4.5 `dim_seller`

- Seller segment phan bo:
  - `fashion`: 25%
  - `beauty`: 20%
  - `electronics`: 15%
  - `grocery`: 10%
  - `marketplace`: 30%
- `cod_share` theo segment:
  - `fashion`, `beauty`, `marketplace`: cao
  - `electronics`: trung binh
  - `grocery`: thap hon
- `pickup_location_id` va `pickup_zone` phai nam trong `TP.HCM`.

### 4.6 `fct_zone_day_context`

- Tao 1 dong cho moi `date x operational_zone`.
- `rain_intensity_local` duoc suy ra tu `dim_calendar.rain_intensity` + `rain_risk_multiplier` tu `config/operational-zones.yaml`.
  - zone co `rain_risk_multiplier >= 1.3` co kha nang nang cap rain them 1 muc (vd `none -> light`, `light -> moderate`).
- `traffic_index_zone` = `traffic_index_city * zone_traffic_multiplier` (doc tu config).
- zone trung tam duoc bien dong traffic manh hon vao weekday va heavy rain.
- `hub_stress_multiplier` tang vao sale day, zone co volume lon, va ngay mua lon.
- `last_mile_risk_multiplier` duoc dung de dieu chinh fail rate, retry rate, dispatch delay.

## 5. Rule sinh orders

### 5.1 Daily volume

So order moi ngay:

`base_daily_orders * volume_multiplier * zone_share_adjustment`

Trong do:

- `base_daily_orders` mac dinh quanh `900-1400`
- weekend tang `5%-12%`
- sale day tang `15%-45%`
- rainy day khong lam giam tao don, nhung lam xau van hanh

### 5.2 Zone share

De xuat share order:

- `Thu Duc`: 12-16%
- `Binh Thanh`: 10-12%
- `Go Vap`: 9-11%
- `Tan Binh`: 8-10%
- `Binh Tan`: 8-10%
- `District 10`, `District 1`, `District 3`, `Phu Nhuan`: muc trung binh
- `Nha Be`, `Hoc Mon`, `Cu Chi`: muc thap

### 5.3 Service mix

Theo zone type:

- urban:
  - `same_day`: 10-18%
  - `next_day`: 55-70%
  - `standard`: phan con lai
- outer_suburban:
  - `same_day`: 0-5%
  - `next_day`: 35-50%
  - `standard`: cao hon

### 5.4 Payment mix

- `COD`: `65%-80%`
- `prepaid`: phan con lai
- `COD amount` phan bo lech phai, tap trung `50000-700000`

### 5.5 Parcel profile

- `parcel_size`:
  - `S`: 50%
  - `M`: 35%
  - `L`: 15%
- `weight_gram` theo `parcel_size`
- `is_fragile` cao hon voi `beauty`, `electronics`

### 5.6 Address realism

`address_type` theo zone:

- trung tam:
  - `office`, `shop_house`, `apartment` cao hon
- ven do:
  - `townhouse`, `boarding_house` cao hon

`address_quality_score`:

- mac dinh `0.72-0.96`
- seller co `address_quality_baseline` thap se keo score xuong
- `boarding_house` va `hem_score` cao lam score giam

`hem_score`:

- `0-1`: 35%
- `2-3`: 45%
- `4-5`: 20%

`customer_available_window`:

- `flexible`: 40%
- `morning`: 15%
- `afternoon`: 25%
- `evening`: 20%
- Dieu chinh theo `address_type`:
  - `office`: `evening` tang len 35%, `morning` giam xuong 5%
  - `boarding_house`: `evening` tang len 30%
  - `apartment`: phan bo gan mac dinh

## 6. Rule sinh shipments

Moi order sinh dung `1 shipment`.

### 6.1 SLA commit

- `same_day`: `8-12` gio
- `next_day`: `18-30` gio
- `standard`: `30-54` gio

Dieu chinh:

- zone `outer_suburban`: cong them `4-10` gio
- sale day va heavy rain khong doi SLA commit, chi lam tang breach

### 6.2 Hub assignment

- `pickup_hub_id` doc tu `pickup_hub_by_seller_zone`
- `delivery_hub_id` doc tu `delivery_hub_by_delivery_zone`
- Neu `pickup_hub_id == delivery_hub_id`, shipment bo qua sort hub (doc `same_hub_skip_sort` tu config). Khong sinh event `ARRIVED_SORT_HUB` va `DEPARTED_SORT_HUB`.
- Neu khac hub, sort hub di qua duoc xac dinh boi `sort_hub_by_delivery_hub`
- `assigned_driver_id` chon tu `delivery_hub_id`
- cung zone va cung config thi hub routing phai lap lai duoc 100%

### 6.3 Final outcome

Base outcome:

- `delivered`: `90%-94%`
- `rts`: `4%-8%`
- `cancelled`: `1%-3%`

Dieu chinh xau:

- `COD` cong `1-2` diem % cho fail/rts
- `address_quality_score < 0.75` cong `3-6` diem % fail
- `heavy rain` cong `2-4` diem % fail
- `hub_load_ratio > 1.05` cong `2-5` diem % breach
- `outer_suburban` cong `1-3` diem % breach

Cancellation rules:

- `cancelled` duoc chia theo stage:
  - `pre_pickup`: 55-70%
  - `post_pickup`: 15-25%
  - `in_transit`: phan con lai
- `pre_pickup` khong sinh delivery attempt
- `post_pickup` co the co `PICKUP_SUCCESS` nhung chua co `OUT_FOR_DELIVERY`
- `in_transit` co the da vao sort hub hoac delivery hub truoc khi huy
- `cancellation_reason_code` chon trong:
  - `customer_cancelled`
  - `seller_unavailable`
  - `ops_cancellation`
  - `damaged_before_dispatch`

### 6.4 Attempt count

- shipment delivered:
  - 1 attempt: `78%-88%`
  - 2 attempts: `10%-18%`
  - 3 attempts: phan con lai
- shipment `rts`:
  - thuong `2-3` attempts

## 7. Rule sinh attempts

### 7.1 Khung gio giao

- `morning`: 09:00-11:30
- `afternoon`: 13:00-16:30
- `evening`: 17:30-20:30

### 7.2 Matching availability

- neu `customer_available_window = evening` ma attempt o `morning`, tang fail
- `office` fail nhieu hon sau 18:00
- `apartment` + `building_restriction_flag = true` fail nhieu hon giua trua va gio cao diem

### 7.3 Failure reason selection

Thu tu uu tien:

1. neu weather xau va zone traffic cao -> xet `bad_weather`
2. neu hub overload -> xet `hub_overcapacity`
3. neu address quality thap -> uu tien `incorrect_address` hoac `address_not_found`
4. neu COD va attempt cuoi ngay -> co the ra `insufficient_cod_cash`
5. cac truong hop con lai -> `customer_unreachable`, `customer_rescheduled`, `customer_refused`

Mix muc tieu:

- `customer_unreachable`: 25-35% fail
- `customer_rescheduled`: 15-25%
- `incorrect_address` + `address_not_found`: 15-25%
- `insufficient_cod_cash`: 5-10%
- `bad_weather`: 5-10%
- `hub_overcapacity`: 5-10%
- `customer_refused`: 5-10%
- `damaged_parcel`: 1-3%

## 8. Rule sinh tracking events

Flow co so:

1. `ORDER_CREATED`
2. `PICKUP_SUCCESS` hoac `PICKUP_DELAYED`
3. `ARRIVED_SORT_HUB` (bo qua neu `pickup_hub_id == delivery_hub_id`)
4. `DEPARTED_SORT_HUB` (bo qua neu `pickup_hub_id == delivery_hub_id`)
5. `ARRIVED_DELIVERY_HUB`
6. `OUT_FOR_DELIVERY`
7. `DELIVERY_FAILED` hoac `DELIVERED`
8. neu fail thi quay lai `OUT_FOR_DELIVERY`
9. neu `rts` thi them `RETURN_INITIATED`, `RETURNED_TO_SELLER`

Nhanh cancellation hop le:

- `ORDER_CREATED -> CANCELLED_BY_CUSTOMER`
- `ORDER_CREATED -> CANCELLED_BY_SELLER`
- `ORDER_CREATED -> PICKUP_SUCCESS -> CANCELLED_IN_TRANSIT`
- `ORDER_CREATED -> PICKUP_SUCCESS -> ARRIVED_SORT_HUB -> CANCELLED_IN_TRANSIT`

Rule timestamp:

- event sau lon hon event truoc
- cach nhau theo khoang random hop ly
- `ingested_at >= event_time`
- mot ty le nho co delayed ingestion

## 9. Rule dirty data

### 9.1 Duplicate events

- `0.5%-2%` event duoc duplicate
- duplicate giu nguyen `event_code`, `shipment_id`
- `event_time` co the bang nhau hoac lech `1-5` phut
- danh dau `is_duplicate_injected = true`

### 9.2 Missing events

- `1%-3%` shipment mat `DEPARTED_SORT_HUB` hoac `ARRIVED_SORT_HUB`
- khong duoc mat `ORDER_CREATED`
- khong duoc mat `DELIVERED` neu final outcome la delivered

### 9.3 Delayed ingestion

- `1%-2%` events co `ingested_at - event_time > 2h`
- nhieu hon o `heavy rain` va `hub_overcapacity`

### 9.4 Noisy descriptions

- cung `event_code = DELIVERY_FAILED` nhung `event_desc` co 2-3 bien the text
- failure detail co the viet khac nhau nhe

## 10. Rule KPI acceptance

Dataset sau khi sinh can dat xap xi cac range sau:

| KPI | Range muc tieu |
| --- | --- |
| `on_time_delivery_rate` | 82%-92% |
| `first_attempt_success_rate` | 75%-88% |
| `average_lead_time_hours` | 12-36 |
| `retry_rate` | 10%-22% |
| `return_to_sender_rate` | 4%-8% |
| `sla_breach_rate` | 8%-18% |
| `hub_backlog_aging_avg_hours` | 2-12 |
| `failure_reason_mix` | customer 40-55%, address 15-25%, ops 5-10%, external 5-10% |

Zone ky vong te hon:

- `Cu Chi`
- `Hoc Mon`
- `Nha Be`
- mot vai ngay peak o `Thu Duc`, `Binh Tan`, `Go Vap`

## 11. Rule implementation order

Thu tu generator nen giu nguyen:

1. Build dimensions.
2. Build calendar effects.
3. Allocate daily order volume by zone.
4. Generate order attributes.
5. Generate shipment outcomes and timing.
6. Generate attempts.
7. Generate tracking events from shipment path.
8. Inject dirty data.
9. Run validation rules.

## 12. Validation checks bat buoc

- so dong `fct_shipments` = so dong `fct_orders`
- moi shipment co it nhat 1 event `ORDER_CREATED`
- shipment delivered co 1 event `DELIVERED`
- shipment rts co `RETURN_INITIATED`
- shipment cancelled co it nhat 1 event `CANCELLED_BY_CUSTOMER`, `CANCELLED_BY_SELLER`, hoac `CANCELLED_IN_TRANSIT`
- `attempt_count` = so dong attempts cua shipment
- `delivered_time` khong nho hon `first_out_for_delivery_time`
- `is_first_attempt_success = true` chi khi `attempt_count = 1` va final outcome delivered
