# Dataset Design Docs

Bo tai lieu nay ghi lai nen tang thiet ke cho bo du lieu synthetic phuc vu bai toan `last-mile delivery analytics` tai `TP.HCM`.

Muc dich cua nhom tai lieu:

- giai thich vi sao bo du lieu duoc thiet ke theo huong nay
- ghi ro cac nguon tham khao cong khai dung de lay schema va van hanh tham chieu
- chot cac gia dinh business truoc khi viet generator
- tao "single source of truth" cho README, schema, SQL marts, va dashboard sau nay

Tai lieu hien co:

- [dataset-origin.md](./dataset-origin.md): Ly do, pham vi, va khoi nguon tham chieu cho bo du lieu.
- [synthetic-core-logic.md](./synthetic-core-logic.md): Core logic de sinh du lieu synthetic theo boi canh TP.HCM.
- [schema-spec.md](./schema-spec.md): Dinh nghia bang, cot, khoa, va quan he.
- [generation-rules.md](./generation-rules.md): Rule sinh volume, phan phoi, correlation, dirty data.
- [project-architecture.md](./project-architecture.md): Kien truc tong the repo, pipeline, va deliverables.
- [bigquery-setup.md](./bigquery-setup.md): Huong dan dua mart len BigQuery bang `gcloud` va `bq`.
- [dashboard-spec.md](./dashboard-spec.md): Dashboard spec cho `Looker Studio`, gom pages, charts, filters, va KPI.
- [feature-backlog.md](./feature-backlog.md): Backlog improve theo muc `must-have`, `nice-to-have`, `show-off`.
- [../config/hub-routing.yaml](../config/hub-routing.yaml): Source of truth cho routing hub theo operational zone.

Nguyen tac su dung:

1. Khong trinh bay bo du lieu nhu du lieu that cua GHN hoac cua bat ky don vi van chuyen nao.
2. Luon mo ta no la `public-inspired, synthetic-localized dataset for HCMC last-mile analytics`.
3. Moi thay doi lon ve schema, event lifecycle, failure taxonomy, hay logic SLA deu phai cap nhat lai tai lieu nay truoc khi sua code generator.
