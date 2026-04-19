# Dataset Origin And Rationale

## 1. Muc tieu bo du lieu

Bo du lieu duoc thiet ke de phuc vu mot project portfolio theo huong `Analytics Engineer Intern` cho bai toan van hanh giao hang chang cuoi tai `TP.HCM`.

Project can the hien du 3 nang luc:

- mo hinh hoa du lieu van hanh thanh cac bang co quan he ro rang
- lam sach va bien doi du lieu bang `SQL`, `Polars`, hoac `PySpark`
- xay dung KPI va dashboard phuc vu quyet dinh van hanh

Vi vay, bo du lieu can du "giong that" o muc:

- co lifecycle giao hang hop ly
- co event log co trinh tu
- co phan phoi metric gan voi ngu canh logistics do thi
- co cac failure reason co y nghia business

No khong can mo phong chi tiet den muc toi uu tuyen duong hay mo hinh tai xe thoi gian thuc.

## 2. Vi sao khong nen lam 100% random synthetic

Neu sinh du lieu hoan toan bang random ma khong co nguon tham chieu:

- schema de bi thieu logic van hanh
- timestamp de mau thuan voi event flow
- KPI de "dep" nhung phi thuc te
- dashboard de co ket qua vo nghia

Do do, bo du lieu nay duoc xay tren nguyen tac:

`public reference for structure + synthetic localization for HCMC operations`

Tuc la:

- hoc `cau truc bang`, `order lifecycle`, va `phan phoi co ban` tu nguon cong khai
- tu sinh lai bo du lieu cho `TP.HCM`
- bo sung cac yeu to dia phuong va van hanh Viet Nam ma public dataset quoc te khong co

## 3. Nguon tham khao chinh

### 3.1 Olist Brazilian E-Commerce Public Dataset

Nguon:

- Kaggle: <https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce>

Vai tro trong thiet ke:

- backbone cho `order`, `customer`, `seller`, `payment`, `delivery promise`, `order status`
- tham khao cach tach nhieu bang lien quan thay vi gom tat ca vao mot bang lon
- tham khao cach tinh cac KPI nhu `on-time delivery`, `lead time`, `purchase to delivery`

Ly do chon:

- kich thuoc du lieu vua du lon de lam benchmark schema
- duoc cong dong dung rong rai cho bai toan analytics
- phu hop voi boi canh e-commerce va fulfillment

Han che:

- khong phai bo du lieu last-mile event log day du
- khong co boi canh Viet Nam
- khong co COD, alley access, traffic/rain season theo TP.HCM

### 3.2 URBANE Last-Mile Operational / Telemetry Data

Nguon tham khao:

- Zenodo search record tham khao: <https://zenodo.org/>

Vai tro trong thiet ke:

- cam hung cho `tracking_events`
- tham khao cach suy nghi theo `event stream`, `attempt`, `operational timestamp`
- ho tro thiet ke bang event thay vi chi co order summary

Ly do chon:

- gan hon voi bai toan `last-mile` so voi nhieu dataset e-commerce thong thuong
- giup project the hien duoc nang luc lam event cleaning va status derivation

Han che:

- khong phai backbone chinh cho business schema
- can chuyen hoa manh truoc khi dua vao boi canh TP.HCM

Ghi chu:

- Tai lieu hien tai coi day la `nguon cam hung event-level`, khong cam ket clone nguyen schema.

### 3.3 Vietnam Administrative Reference Data

Nguon:

- thanglequoc/vietnamese-provinces-database: <https://github.com/thanglequoc/vietnamese-provinces-database>

Vai tro trong thiet ke:

- lay danh sach `province`, `district`, `ward` hop le
- chon pham vi `TP.HCM-only`
- tranh viec dat ten dia danh tuy y hoac sai dinh dang hanh chinh

Ly do chon:

- phu hop cho viec localize geography
- de tai su dung cho dashboard map, operational-zone slicing, va ward-level quality score
- co the dung lam nguon tham chieu cho `ward` that cua `TP.HCM` theo cau truc hanh chinh moi nhat

Han che:

- chi la du lieu hanh chinh
- khong phan anh truc tiep hanh vi logistics

## 4. Vi sao chot pham vi TP.HCM

Pham vi `TP.HCM-only` duoc chon vi:

- giong boi canh van hanh do thi va last-mile nhat
- de mo ta SLA va failure logic thuyet phuc hon
- giam do phuc tap khi phai synthetic toan quoc
- giup dashboard tap trung vao zone / hub / address pattern

### Boi canh hanh chinh 2025

Tu 2025, TP.HCM thuc hien co cau truc lai hanh chinh: tang quan/huyen bi giai the, TP truc tiep quan ly phuong/xa. TP.HCM moi (sau nhap voi Binh Duong va Ba Ria - Vung Tau) gom 113 phuong + 54 xa + 1 dac khu Con Dao.

Project nay chi mo phong phan TP.HCM goc (truoc nhap), su dung 67 phuong/xa thuc te trong file tham chieu `config/tphcm_operational_wards.csv`. De phuc vu logistics, cac phuong/xa duoc nhom thanh 14 **operational zone** co dac diem dia ly va van hanh tuong dong.

Pham vi nay cho phep bo sung cac bien dia phuong hoa co y nghia:

- `operational_zone` (nhom phuong/xa)
- `ward` (phuong/xa thuc te)
- `address_type`
- `hem_score`
- `traffic_zone`
- `rainy_day`
- `customer_available_window`

Quyet dinh duoc chot them:

- `seller pickup` chi nam trong `TP.HCM`
- `ward` trong bo du lieu khong duoc dat ten synthetic; phai duoc trich tu nguon tham chieu hanh chinh that
- `operational_zone` la nhom phuong/xa phuc vu hub routing va dashboard slicing, khong phai don vi hanh chinh chinh thuc

## 5. Tuyen bo ban chat bo du lieu

Bo du lieu duoc cong bo theo cach mo ta sau:

> A synthetic HCMC last-mile delivery dataset inspired by public e-commerce and urban logistics references, designed for analytics engineering practice.

Nhung dieu can neu ro:

- day khong phai du lieu that cua GHN
- day khong phai du lieu an danh hoa tu van don that
- day la bo du lieu synthetic co tham chieu cau truc va van hanh tu nguon cong khai

## 6. Cac quyet dinh thiet ke duoc chot tu tai lieu nay

1. Su dung `Olist` lam backbone cho business schema.
2. Su dung nguon `last-mile event` chi de thiet ke logic `tracking_events` va `delivery_attempts`.
3. Localize geography sang `TP.HCM-only`.
4. Bo sung `COD`, `address difficulty`, `rain`, `traffic`, `reschedule`, `customer unreachable`.
5. Uu tien bo du lieu phuc vu `analytics engineering`, khong uu tien mo hinh ML phuc tap.

## 7. Cac rui ro va cach giam

Rui ro:

- du lieu synthetic qua dep, it noise
- event flow qua sach, khong co duplicate hay timestamp anomaly
- KPI dong deu giua cac operational zone, khong ra insight

Cach giam:

- co chu dong sinh `dirty data` o muc kiem soat duoc
- tao `zone-level` va `address-level` khac biet he thong
- tao volume peak vao sale day, rainy day, weekend
- tao mot ty le nho event duplicate, delayed scan, missing scan

## 8. Pham vi tai lieu tiep theo

Tai lieu nay chi tra loi cau hoi:

- bo du lieu den tu dau
- vi sao chon cac nguon nay
- vi sao localize theo huong TP.HCM

Phan con lai ve `schema`, `event lifecycle`, `business rules`, `failure taxonomy`, va `correlation logic` duoc mo ta trong [synthetic-core-logic.md](./synthetic-core-logic.md).
