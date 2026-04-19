# Synthetic Core Logic

## 1. Bai toan trung tam

Bo du lieu mo phong van hanh `last-mile delivery` trong noi thanh va ven do `TP.HCM`, phuc vu cac cau hoi analytics:

- Hub nao dang co backlog cao?
- Zone nao co `SLA breach` cao bat thuong?
- Ty le giao thanh cong lan dau giam do dau?
- COD, mua, dia chi kho tim, va peak load anh huong the nao den giao hang?
- Failure reason nao la nguyen nhan chinh cua retry va return?

Vi duoc thiet ke cho `analytics engineering`, logic sinh du lieu phai ho tro:

- event cleaning
- status derivation
- fact/dim modeling
- KPI aggregation
- dashboard filtering theo thoi gian, zone, hub, service type

## 2. Don vi mo phong

Don vi business goc:

- `order`: giao dich dat hang
- `shipment`: don giao van hanh
- `tracking_event`: su kien xu ly hoac di chuyen
- `delivery_attempt`: moi lan tai xe thu giao

Don vi tham chieu:

- `hub`
- `operational_zone` (nhom phuong/xa co dac diem dia ly tuong dong)
- `ward` (phuong/xa)
- `driver`
- `seller`
- `calendar_day`

## 3. Pham vi dia ly TP.HCM

### 3.1 Boi canh hanh chinh 2025

Tu 2025, TP.HCM thuc hien co cau truc lai hanh chinh:
- Tang quan/huyen bi giai the; TP truc tiep quan ly phuong/xa
- TP.HCM moi (sau nhap voi Binh Duong va Ba Ria - Vung Tau) gom 113 phuong + 54 xa + 1 dac khu Con Dao

### 3.2 Scope mo phong

Project nay chi mo phong phan TP.HCM goc (truoc nhap), su dung 67 phuong/xa thuc te tu file tham chieu `config/tphcm_operational_wards.csv`. De phuc vu logistics, cac phuong/xa duoc nhom thanh 14 **operational zone**:

- `District 1`
- `District 3`
- `District 5`
- `District 10`
- `Binh Thanh`
- `Phu Nhuan`
- `Go Vap`
- `Tan Binh`
- `Thu Duc`
- `Binh Tan`
- `District 12`
- `Nha Be`
- `Hoc Mon`
- `Cu Chi`

Muc dich:

- co zone trung tam mat do cao
- co zone cu dan dong, nhieu hem nho
- co zone ven do, SLA dai hon
- co du bien thien de dashboard tao ra insight

## 4. Khung bang du lieu toi thieu

### 4.1 Dimension tables

- `dim_location`
- `dim_hub`
- `dim_driver`
- `dim_seller`
- `dim_calendar`

### 4.2 Fact tables

- `fct_zone_day_context`
- `fct_orders`
- `fct_shipments`
- `fct_tracking_events`
- `fct_delivery_attempts`

### 4.3 Mart tables

- `mart_order_intake_daily`
- `mart_ops_daily`
- `mart_hub_performance`
- `mart_zone_performance`
- `mart_failure_reason`

## 5. Event lifecycle chinh

Moi shipment nen di qua mot flow co truc:

`created -> picked_up -> arrived_sort_hub -> arrived_delivery_hub -> out_for_delivery -> delivered`

Neu `pickup_hub_id == delivery_hub_id` (cung hub), shipment bo qua sort hub:

`created -> picked_up -> arrived_delivery_hub -> out_for_delivery -> delivered`

Nhanh phu co the xay ra:

- `out_for_delivery -> delivery_failed -> out_for_delivery -> delivered`
- `out_for_delivery -> delivery_failed -> out_for_delivery -> delivery_failed -> returned_to_sender`
- `created -> pickup_delayed`
- `arrived_delivery_hub -> delayed_at_hub`

Nguyen tac:

- khong sinh event theo cach doc lap hoan toan
- event sau phai bi rang buoc boi event truoc
- timestamp phai ton trong thu tu nghiep vu

## 6. Core business assumptions

### 6.1 Service mix

Tap service de xuat:

- `same_day`
- `next_day`
- `standard`

Logic:

- `same_day` chu yeu ap dung cho zone noi thanh, khoang cach ngan
- `next_day` pho bien nhat
- `standard` dung cho tuyen ven do, dia chi kho, hoac backlog cao

### 6.2 Payment mix

Tap payment:

- `COD`
- `prepaid`

Gia dinh:

- `COD` chiem ty trong cao, vi du `65%-80%`
- `COD` lam tang nhe xac suat giao that bai
- `COD` cho phep failure reason rieng nhu `insufficient_cod_cash`

### 6.3 Address realism

Moi order nen co cac bien bo sung:

- `address_type`: `apartment`, `townhouse`, `office`, `shop_house`, `boarding_house`
- `address_quality_score`
- `hem_score`
- `building_restriction_flag`

Gia dinh:

- `apartment` va `office` de fail hon trong gio lam viec
- `boarding_house` va `hem_score` cao de tang `address_not_found`
- `address_quality_score` thap de tang retry va lead time

### 6.4 Weather and traffic

Moi ngay co the co:

- `rain_intensity`
- `traffic_index`
- `is_weekend`
- `is_sale_day`

Gia dinh:

- mua lon tang delay va retry
- `dim_calendar` chi sinh `city-day` baseline; bien dong theo zone duoc dua vao `fct_zone_day_context`
- zone trung tam co `traffic_index_zone` cao hon thong qua `zone_traffic_multiplier`
- zone de ngap/mua nhieu hon co `rain_intensity_local` cao hon thong qua `rain_risk_multiplier`
- `sale_day` tang order volume, tang `hub_load_ratio`, giam on-time rate

## 7. Failure taxonomy

Tap failure reason de xuat:

- `customer_unreachable`
- `customer_rescheduled`
- `incorrect_address`
- `address_not_found`
- `customer_refused`
- `insufficient_cod_cash`
- `bad_weather`
- `hub_overcapacity`
- `damaged_parcel`

Nguyen tac:

- phai co ly do lien quan khach hang
- phai co ly do lien quan dia chi
- phai co ly do lien quan van hanh noi bo
- phai co ly do lien quan moi truong

## 8. Correlation logic can co

Khong sinh cot doc lap. Can co tuong quan toi thieu:

1. Zone ven do co lead time cao hon zone trung tam.
2. `COD` co fail rate cao hon `prepaid`.
3. `Rainy day` co retry rate cao hon ngay thuong.
4. `Sale day` lam `hub_load_ratio` tang va `SLA breach` tang.
5. `Address_quality_score` thap lam `address_not_found` va `customer_unreachable` tang.
6. `Apartment` va `office` co fail rate cao hon o cac khung gio khach vang mat.
7. `Same_day` co SLA rat chat; neu hub qua tai thi breach tang manh hon cac service khac.

## 9. Dirty-data logic co chu dich

De project giong bai toan that, can chu dong sinh mot luong nho dirty data:

- duplicate tracking events
- missing event scan
- delayed event ingestion
- status text khong dong nhat nhung event code van dung
- timestamp outlier nho, nhung khong pha vo toan bo flow

Ty le dirty data nen nho va kiem soat duoc de van co the lam sach bang SQL/Polars:

- `0.5%-2%` duplicate event
- `1%-3%` missing non-critical scan
- `1%-2%` delayed scan ingestion

## 10. KPI muc tieu bo du lieu phai ho tro

Bo du lieu sau khi sinh phai ho tro tinh it nhat cac KPI sau:

- `on_time_delivery_rate`
- `first_attempt_success_rate`
- `average_lead_time_hours`
- `retry_rate`
- `return_to_sender_rate`
- `sla_breach_rate`
- `hub_backlog_aging`
- `failure_reason_mix`

Neu mot bang synthetic khong giup tinh duoc nhung KPI nay, can xem lai schema hoac event logic.

## 11. Quy mo de xuat cho portfolio

Quy mo hop ly de vua du sau cho pipeline va dashboard:

- `80k-150k` orders
- `8-15` hubs
- `300k-900k` tracking events
- `100k-250k` delivery attempts
- `90` ngay du lieu

Muc tieu cua quy mo nay:

- du lon de co bai toan clean va aggregate that su
- van nhe de chay duoc local bang `Polars`, `DuckDB`, `BigQuery`, hoac `Postgres`

## 12. Tuyen bo implementation

Trong code generator ve sau, thu tu uu tien nen la:

1. Sinh `calendar`, `operational zones`, `ward`, `hub`, `seller`, `driver`.
2. Sinh `orders` theo volume pattern ngay va zone.
3. Sinh `shipment summary` theo service, COD, address difficulty, weather, hub load.
4. Sinh `tracking_events` theo lifecycle rang buoc.
5. Sinh `delivery_attempts` dua tren final outcome va failure path.
6. Inject dirty data co kiem soat.

## 13. Tieu chi danh gia bo synthetic da dat chua

Bo du lieu duoc xem la dat neu:

- nhin vao da thay dung ngu canh TP.HCM
- KPI khac nhau giua zone, hub, va service type
- co the viet SQL model ro rang tu raw -> staging -> mart
- co du anomaly nho de the hien kha nang cleaning
- dashboard rut ra duoc it nhat 5 insight hop ly

Neu chua dat cac tieu chi nay, khong nen day manh vao phan visualization; can sua lai logic sinh du lieu truoc.
