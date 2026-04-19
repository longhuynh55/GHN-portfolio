# Insight Memo — HCMC Last-Mile Delivery Analytics

## Boi canh
Bo du lieu synthetic mo phong van hanh giao hang chang cuoi (last-mile) tai TP.HCM trong 90 ngay, bao gom 100,000 don hang, 14 operational zones, 10 delivery hubs, va 250 tai xe.

## Cac insight chinh

### 1. SLA breach tap trung o zone noi thanh (urban)
Zones noi thanh nhu District 1 (14.7%), District 3 (14.9%), Phu Nhuan (14.5%) co ty le vi pham SLA cao nhat, bat chap khoang cach ngan den trung tam. Nguyen nhan chinh la mat do giao dong (traffic_index cao) ket hop mat do don hang lon (order_share_hint cao), gay tai hub va cham xu ly.

### 2. Customer unreachable la nguyen nhan fail pho bien nhat
Chiem 30.9% tat ca failure, gap doi so voi nguyen nhan tiep theo (customer_rescheduled 19.9%). Dieu nay cho thay van de "lien he khach hang" la diem nghen co ban cua last-mile, dac biet voi don COD cao (65-80% payment mix).

### 3. COD khong lam tang SLA breach dang ke, nhung tang failure rate
Ty le giao that bai cua don COD cao hon prepaid do them failure reason "insufficient_cod_cash" (7.8% failures). Tuy nhien, SLA breach khong chinh phu thuoc vao COD — no phu thuoc vao hub load va weather.

### 4. Mua lon tang lead time nhung khong phai nguyen nhan chinh cua SLA breach
Heavy rain tang avg lead time tu 19.4h len 20.1h, va breach rate tu 17.2% len 17.9%. Tuy nhien, anh huong tuong doi nhe cho thay he thong da co kha nang thich ung voi thoi tiet, va SLA breach chinh phu thuoc vao mat do don hang va hub capacity.

### 5. Zone ven do (outer_suburban) can SLA rieng
Cu Chi, Hoc Mon, Nha Be co lead time cao hon nhung SLA breach rate thap hon do duoc cap SLA commit thoang hon (+4-10 gio). Day la thiet ke hop ly — cho thay viec dieu chinh SLA theo zone type la can thiet.

### 6. Hub overcapacity la van de van hanh noi bo quan trong
Chiem 8.5% failures va xuat hien chu yeu vao sale day khi hub_load_ratio > 1.05. Day la diem co the toi uu bang cach tang capacity hoac phan bo lai routing.

### 7. First-attempt success rate 82% — con cho trong cai thien
Voi 18% shipment can retry, co hoi cai thien bang cach: toi uu khung gio giao theo customer_available_window, tang address quality (qua seller onboarding), va giam mat do tai xe cao diem.
