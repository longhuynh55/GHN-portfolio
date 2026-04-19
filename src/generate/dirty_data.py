"""Module inject dirty data vao tracking events.

Mo phong cac van de chat luong du lieu thuc te:
- Duplicate events
- Missing events (non-critical)
- Delayed ingestion
- Noisy descriptions cho DELIVERY_FAILED

Tuân thủ rules trong docs/generation-rules.md section 9.
"""

from __future__ import annotations

import random
from datetime import timedelta
from typing import Any

import polars as pl

# --- Cac bien the text mo ta cho DELIVERY_FAILED ---
_NOISY_DELIVERY_FAILED_DESCS: list[list[str]] = [
    # Bien the 1: khach khong nghe may
    [
        "Khach hang khong nghe dien thoai, thu lai sau",
        "Khach khong nghe may, lien he khong duoc",
        "Khach hang khong phan hoi cuoc goi, giao lai sau",
    ],
    # Bien the 2: dia chi khong dung
    [
        "Dia chi giao hang khong chinh xac, can xac nhan lai",
        "Khong tim thay dia chi giao, can cap nhat",
        "Dia chi khong hop le, yeu cau nguoi mua cap nhat",
    ],
    # Bien the 3: khach tu choi
    [
        "Khach hang tu choi nhan hang",
        "Nguoi nhan tu choi, khong chap nhan don hang",
        "Khach tu choi nhan, don bi huy bo",
    ],
    # Bien the 4: thoi tiet xau
    [
        "Giao hang that bai do thoi tiet xau",
        "Mua lon, khong the giao hang dung hen",
        "Thoi tiet khong thuan loi, giao that bai",
    ],
    # Bien the 5: hub qua tai
    [
        "Hub qua tai, khong xu ly kip don hang",
        "Ton dong tai hub, giao hang bi tre",
        "Hub qua cong suat, khong the dispatch",
    ],
    # Bien the 6: COD khong du tien
    [
        "Khach hang khong du tien COD",
        "So tien COD lon hon tien mat khach co",
        "Khach khong chuan bi du tien mat cho don COD",
    ],
    # Bien the 7: dia chi kho tim (hem nho)
    [
        "Dia chi o hem nho, tai xe khong tim duoc",
        "Hem qua hep, khong the di vao giao hang",
        "Nha o trong hem sau, khong tim thay so nha",
    ],
    # Bien the 8: khach xin doi gio
    [
        "Khach hang xin doi lich giao",
        "Nguoi nhan yeu cau giao lai vao khung gio khac",
        "Khach reschedule, hen giao lai buoi sau",
    ],
    # Bien the 9: hang hong
    [
        "Hang hoa bi hong trong luc van chuyen",
        "Kien hang bi vo, khong giao duoc",
        "Damaged parcel, khach tu choi nhan",
    ],
    # Bien the 10: general
    [
        "Giao hang that bai, ly do chua xac dinh",
        "Delivery failed, can xu ly them",
        "Giao khong thanh cong, can kiem tra lai",
    ],
]


def _generate_event_id(rng: random.Random) -> str:
    """Tao event_id moi dang EVT-xxxxxxxx."""
    raw = rng.randint(1, 99_999_999)
    return f"EVT-{raw:08d}"


def _inject_duplicates(
    events: pl.DataFrame,
    rng: random.Random,
    duplicate_rate: float,
) -> pl.DataFrame:
    """9.1 Duplicate events — 0.5%-2% events duoc duplicate.

    - Giu nguyen event_code, shipment_id
    - event_time co the giong hoac lech 1-5 phut
    - Danh dau is_duplicate_injected = true tren dong duplicate
    - Tao event_id moi cho dong duplicate
    """
    if duplicate_rate <= 0.0:
        return events

    n_events = events.height
    n_duplicates = max(0, int(n_events * duplicate_rate))
    if n_duplicates == 0:
        return events

    # Chon ngau nhien cac event de duplicate
    indices_to_dup = sorted(rng.sample(range(n_events), k=min(n_duplicates, n_events)))

    # Lay cac dong goc can duplicate
    originals = events[indices_to_dup].to_dicts()

    duplicate_rows: list[dict[str, Any]] = []
    for row in originals:
        dup_row = dict(row)
        # Tao event_id moi
        dup_row["event_id"] = _generate_event_id(rng)
        # Offset event_time 0-5 phut (50% co offset, 50% giu nguyen)
        if rng.random() < 0.5:
            offset_minutes = rng.randint(1, 5)
            dup_row["event_time"] = dup_row["event_time"] + timedelta(minutes=offset_minutes)
        # Danh dau la duplicate
        dup_row["is_duplicate_injected"] = True
        # ingested_at phai >= event_time moi
        if dup_row["ingested_at"] < dup_row["event_time"]:
            dup_row["ingested_at"] = dup_row["event_time"] + timedelta(minutes=rng.randint(0, 2))
        duplicate_rows.append(dup_row)

    if not duplicate_rows:
        return events

    dup_df = pl.DataFrame(duplicate_rows, schema=events.schema)
    return pl.concat([events, dup_df])


def _inject_missing_events(
    events: pl.DataFrame,
    shipments: pl.DataFrame,
    rng: random.Random,
    missing_rate: float,
) -> pl.DataFrame:
    """9.2 Missing events — 1%-3% shipment mat event khong critical.

    - Chi xoa DEPARTED_SORT_HUB hoac ARRIVED_SORT_HUB
    - Khong xoa ORDER_CREATED
    - Khong xoa DELIVERED neu final_outcome la delivered
    """
    if missing_rate <= 0.0:
        return events

    # Lay danh sach shipment va final_outcome
    shipment_outcomes: dict[str, str] = {}
    for row in shipments.to_dicts():
        shipment_outcomes[row["shipment_id"]] = row["final_outcome"]

    # Chon ngau nhien shipment de mat event
    # Sap xep de dam bao thu tu xac dinh (unique() khong dam bao ordering)
    all_shipment_ids = sorted(events["shipment_id"].unique().to_list())
    n_target = max(1, int(len(all_shipment_ids) * missing_rate))
    target_ids = set(rng.sample(all_shipment_ids, k=min(n_target, len(all_shipment_ids))))

    # Event codes duoc phep xoa (non-critical)
    removable_codes = {"DEPARTED_SORT_HUB", "ARRIVED_SORT_HUB"}

    # Xay dung danh sach index can giu lai
    events_dicts = events.to_dicts()

    # Tap cac event_code khong duoc phep xoa tuyet doi
    protected_codes = {"ORDER_CREATED"}

    indices_to_remove: set[int] = set()
    for idx, row in enumerate(events_dicts):
        sid = row["shipment_id"]
        if sid not in target_ids:
            continue
        code = row["event_code"]
        # Khong xoa event duoc bao ve
        if code in protected_codes:
            continue
        # Khong xoa DELIVERED neu shipment delivered
        if code == "DELIVERED" and shipment_outcomes.get(sid) == "delivered":
            continue
        # Chi xoa event trong danh sach removable
        if code in removable_codes:
            indices_to_remove.add(idx)

    if not indices_to_remove:
        return events

    # Giu lai cac dong khong bi xoa
    keep_mask = [i for i in range(events.height) if i not in indices_to_remove]
    return events[keep_mask]


def _inject_delayed_ingestion(
    events: pl.DataFrame,
    shipments: pl.DataFrame,
    rng: random.Random,
    delayed_rate: float,
) -> pl.DataFrame:
    """9.3 Delayed ingestion — 1%-2% events co ingested_at - event_time > 2h.

    - Nhieu hon khi heavy rain va hub_overcapacity
    - Dat ingested_at = event_time + random 2-8h
    """
    if delayed_rate <= 0.0:
        return events

    n_events = events.height
    if n_events == 0:
        return events

    # Xay dung lookup: shipment_id -> (rain, hub_load_ratio) de tang xac suat delay
    shipment_context: dict[str, tuple[str, float]] = {}
    for row in shipments.to_dicts():
        rain = row.get("rain_intensity_at_last_mile", "none")
        hub_load = row.get("hub_load_ratio_at_dispatch", 1.0)
        shipment_context[row["shipment_id"]] = (rain, hub_load)

    # Xac dinh index cac event se bi delay
    # Tang xac suat cho heavy rain va hub_overcapacity
    base_delay = delayed_rate
    indices_to_delay: list[int] = []

    for idx in range(n_events):
        row = events.row(idx, named=True)
        sid = row["shipment_id"]
        rain, hub_load = shipment_context.get(sid, ("none", 1.0))

        # Tang xac suat delay cho heavy rain va hub overload
        effective_rate = base_delay
        if rain == "heavy":
            effective_rate += 0.01
        if rain == "moderate":
            effective_rate += 0.005
        if hub_load > 1.05:
            effective_rate += 0.005

        if rng.random() < effective_rate:
            indices_to_delay.append(idx)

    if not indices_to_delay:
        return events

    # Chuyen sang list dicts de sua
    rows = events.to_dicts()
    for idx in indices_to_delay:
        event_time = rows[idx]["event_time"]
        # Delay 2-8h
        delay_hours = rng.uniform(2.0, 8.0)
        new_ingested = event_time + timedelta(hours=delay_hours)
        # Chi tang ingested_at, khong giam
        if new_ingested > rows[idx]["ingested_at"]:
            rows[idx]["ingested_at"] = new_ingested

    return pl.DataFrame(rows, schema=events.schema)


def _inject_noisy_descriptions(
    events: pl.DataFrame,
    rng: random.Random,
) -> pl.DataFrame:
    """9.4 Noisy descriptions — cho DELIVERY_FAILED event_desc co 2-3 bien the text.

    Moi failure reason co nhom bien the rieng, viec viet khac nhau nhe.
    """
    # Tim cac dong DELIVERY_FAILED
    failed_mask = events["event_code"] == "DELIVERY_FAILED"
    if not failed_mask.any():
        return events

    rows = events.to_dicts()
    n_variants = len(_NOISY_DELIVERY_FAILED_DESCS)

    for i in range(len(rows)):
        if rows[i]["event_code"] != "DELIVERY_FAILED":
            continue
        # Chon ngau nhien nhom bien the
        variant_group = _NOISY_DELIVERY_FAILED_DESCS[rng.randint(0, n_variants - 1)]
        rows[i]["event_desc"] = rng.choice(variant_group)

    return pl.DataFrame(rows, schema=events.schema)


def _renumber_sequence(events: pl.DataFrame) -> pl.DataFrame:
    """Danh lai source_sequence_no trong moi shipment de dam bao lien tuc.

    Sau khi inject duplicates va remove missing events, thu tu trong moi
    shipment can duoc danh lai tu 1 den N.
    """
    # Sap xep theo shipment_id, event_time de duy tri thu tu thoi gian
    events = events.sort(["shipment_id", "event_time"])

    # Lay danh sach shipment_id va tao sequence moi
    shipment_ids = events["shipment_id"].to_list()
    new_sequences: list[int] = []

    current_shipment = None
    seq = 0
    for sid in shipment_ids:
        if sid != current_shipment:
            current_shipment = sid
            seq = 1
        else:
            seq += 1
        new_sequences.append(seq)

    return events.with_columns(pl.Series("source_sequence_no", new_sequences, dtype=pl.Int32))


def inject_dirty_data(
    events: pl.DataFrame,
    shipments: pl.DataFrame,
    seed: int,
    config: dict[str, Any],
) -> pl.DataFrame:
    """Inject dirty data vao tracking events DataFrame.

    Thu tu ap dung (quan trong):
    1. Duplicate events (them dong) — 9.1
    2. Missing events (xoa dong) — 9.2
    3. Delayed ingestion (sua ingested_at) — 9.3
    4. Noisy descriptions (sua event_desc) — 9.4
    5. Renumber source_sequence_no

    Args:
        events: fct_tracking_events DataFrame
        shipments: fct_shipments DataFrame (cho context final_outcome, weather)
        seed: Seed cho random generator
        config: Dict tu dataset.default.yaml, doc config["mix"] cho rates

    Returns:
        DataFrame events da inject dirty data
    """
    # Khoi tao RNG voi seed offset rieng (khac cac generator khac)
    rng = random.Random(seed + 99)

    # Doc rates tu config, co fallback neu khong co
    mix = config.get("mix", {})
    duplicate_rate = _resolve_rate(
        rng,
        mix.get("duplicate_event_rate_min", 0.005),
        mix.get("duplicate_event_rate_max", 0.020),
    )
    missing_rate = _resolve_rate(
        rng,
        mix.get("missing_event_rate_min", 0.010),
        mix.get("missing_event_rate_max", 0.030),
    )
    delayed_rate = _resolve_rate(
        rng,
        mix.get("delayed_ingestion_rate_min", 0.010),
        mix.get("delayed_ingestion_rate_max", 0.020),
    )

    # Check feature flag
    features = config.get("features", {})
    if not features.get("enable_dirty_data", True):
        return events

    # Dam bao cot is_duplicate_injected ton tai, mac dinh false
    if "is_duplicate_injected" not in events.columns:
        events = events.with_columns(pl.lit(False).alias("is_duplicate_injected"))
    else:
        events = events.with_columns(pl.col("is_duplicate_injected").fill_null(False))

    # Step 1: Duplicate events (them dong)
    events = _inject_duplicates(events, rng, duplicate_rate)

    # Step 2: Missing events (xoa dong)
    events = _inject_missing_events(events, shipments, rng, missing_rate)

    # Step 3: Delayed ingestion (sua ingested_at)
    events = _inject_delayed_ingestion(events, shipments, rng, delayed_rate)

    # Step 4: Noisy descriptions (sua event_desc)
    events = _inject_noisy_descriptions(events, rng)

    # Step 5: Renumber source_sequence_no
    events = _renumber_sequence(events)

    return events


def _resolve_rate(rng: random.Random, rate_min: float, rate_max: float) -> float:
    """Lay gia tri rate ngau nhien trong range [min, max].

    Dam bao min <= max va ca hai >= 0.
    """
    rate_min = max(0.0, rate_min)
    rate_max = max(rate_min, rate_max)
    return rng.uniform(rate_min, rate_max)
