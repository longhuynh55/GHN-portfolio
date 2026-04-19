"""Transform layer — lam sach va lam giau raw data bang Polars.

Doc tu data/raw/*.parquet, thuc hien:
1. Deduplicate tracking events (loai dong is_duplicate_injected = true)
2. Danh lai source_sequence_no theo thu tu thoi gian moi shipment
3. Derive lead_time_hours tu order_created_at den outcome_time
4. Derive retry_count tu so lan OUT_FOR_DELIVERY moi shipment
5. Derive is_sla_breached so sanh lead_time_hours voi sla_commit_hours
6. Derive is_first_attempt_success tu final_outcome va attempt_count
7. Xuat tat ca bang da xu ly ra data/processed/

Su dung: python -m src.transform.main --root .
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import polars as pl
import yaml

# ---------------------------------------------------------------------------
# Doc config va path
# ---------------------------------------------------------------------------


def _load_yaml(path: Path) -> dict[str, Any]:
    """Doc file YAML, tra ve dict."""
    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict):
        raise ValueError(f"Expected mapping in {path}")
    return data


def _resolve_paths(root: Path) -> tuple[Path, Path]:
    """Tra ve (raw_dir, processed_dir) tu dataset config."""
    config_path = root / "config" / "dataset.default.yaml"
    config = _load_yaml(config_path)
    raw_dir = root / config["outputs"]["raw_dir"]
    processed_dir = root / config["outputs"]["processed_dir"]
    return raw_dir, processed_dir


# ---------------------------------------------------------------------------
# Doc raw parquet
# ---------------------------------------------------------------------------


def _read_parquet_safe(directory: Path, name: str) -> pl.DataFrame | None:
    """Doc parquet file, tra ve None neu khong ton tai."""
    path = directory / f"{name}.parquet"
    if not path.exists():
        return None
    return pl.read_parquet(path)


# ---------------------------------------------------------------------------
# Deduplicate tracking events
# ---------------------------------------------------------------------------


def deduplicate_events(events: pl.DataFrame) -> pl.DataFrame:
    """Loai bo duplicate tracking events.

    - Xoa cac dong co is_duplicate_injected = true
    - Sap xep lai theo shipment_id, event_time
    - Danh lai source_sequence_no tu 1 den N moi shipment

    Args:
        events: Bang fct_tracking_events goc (co the chua duplicates)

    Returns:
        Bang events da lam sach, voi source_sequence_no lien tuc
    """
    # Loc bo duplicates — chi giu dong co is_duplicate_injected = false hoac null
    if "is_duplicate_injected" in events.columns:
        cleaned = events.filter(
            pl.col("is_duplicate_injected").is_not_null() & ~pl.col("is_duplicate_injected")
            | pl.col("is_duplicate_injected").is_null()
        )
    else:
        cleaned = events

    # Sap xep theo shipment_id, event_time de dam bao thu tu thoi gian dung
    cleaned = cleaned.sort(["shipment_id", "event_time"])

    # Danh lai source_sequence_no lien tuc moi shipment
    # Su dung cumsum de tao sequence tang dan trong moi group
    cleaned = cleaned.with_columns(
        pl.col("shipment_id")
        .rle_id()  # tao group id cho moi shipment lien tuc
        .alias("_group_id")
    )

    # Dem thu tu trong moi group
    cleaned = cleaned.with_columns(
        (pl.col("_group_id").cum_count().over("_group_id")).alias("source_sequence_no")
    )

    # Xoa cot phu
    cleaned = cleaned.drop("_group_id")

    return cleaned


# ---------------------------------------------------------------------------
# Rebuild shipment status tu event stream
# ---------------------------------------------------------------------------


def rebuild_shipment_status(
    shipments: pl.DataFrame,
    events_cleaned: pl.DataFrame,
) -> pl.DataFrame:
    """Rebuild shipment_status tu event stream da lam sach.

    Dua tren event cuoi cung (theo thoi gian) cua moi shipment de suy ra status:
    - DELIVERED -> "delivered"
    - RETURNED_TO_SELLER -> "returned_to_seller"
    - CANCELLED_* -> "cancelled"
    - DELIVERY_FAILED (va khong co event thanh cong nao sau) -> "delivery_failed"
    - Con lai giu nguyen status goc

    Args:
        shipments: Bang fct_shipments goc
        events_cleaned: Bang events da deduplicate

    Returns:
        fct_shipments voi cot shipment_status duoc rebuild tu events
    """
    # Tim event cuoi cung cua moi shipment (theo thoi gian)
    last_events = (
        events_cleaned.sort(["shipment_id", "event_time"])
        .group_by("shipment_id")
        .agg(
            [
                pl.col("event_code").last().alias("_last_event_code"),
            ]
        )
    )

    # Join voi shipments va rebuild status
    shipments = shipments.join(last_events, on="shipment_id", how="left")

    # Tao cot status moi — uu tien status tu event, fallback ve status goc
    # Xay dung dieu kien theo thu tu uu tien
    shipments = shipments.with_columns(
        pl.when(pl.col("_last_event_code") == "DELIVERED")
        .then(pl.lit("delivered"))
        .when(pl.col("_last_event_code") == "RETURNED_TO_SELLER")
        .then(pl.lit("returned_to_seller"))
        .when(pl.col("_last_event_code") == "RETURN_INITIATED")
        .then(pl.lit("return_in_progress"))
        .when(
            pl.col("_last_event_code").is_in(
                ["CANCELLED_BY_CUSTOMER", "CANCELLED_BY_SELLER", "CANCELLED_IN_TRANSIT"]
            )
        )
        .then(pl.lit("cancelled"))
        .otherwise(pl.col("shipment_status"))
        .alias("shipment_status")
    )

    # Xoa cot phu
    shipments = shipments.drop("_last_event_code")

    return shipments


# ---------------------------------------------------------------------------
# Derive lead_time_hours
# ---------------------------------------------------------------------------


def derive_lead_time(
    shipments: pl.DataFrame,
    orders: pl.DataFrame,
) -> pl.DataFrame:
    """Tinh lead_time_hours tu order_created_at den outcome_time.

    outcome_time = coalesce(delivered_time, returned_time, cancelled_time)
    lead_time_hours = (outcome_time - order_created_at) / 3600 seconds

    Args:
        shipments: Bang fct_shipments
        orders: Bang fct_orders (can cot order_id, order_created_at)

    Returns:
        fct_shipments voi cot lead_time_hours duoc cap nhat
    """
    # Lay order_created_at tu fct_orders
    order_times = orders.select(["order_id", "order_created_at"])

    shipments = shipments.join(order_times, on="order_id", how="left")

    # Tinh outcome_time = coalesce(delivered, returned, cancelled)
    shipments = shipments.with_columns(
        pl.coalesce(["delivered_time", "returned_time", "cancelled_time"]).alias("_outcome_time")
    )

    # Tinh lead_time_hours
    shipments = shipments.with_columns(
        ((pl.col("_outcome_time") - pl.col("order_created_at")).dt.total_seconds() / 3600.0)
        .round(2)
        .alias("lead_time_hours")
    )

    # Xoa cot phu — giu lai order_created_at de cac buoc sau co the dung
    shipments = shipments.drop(["_outcome_time"])

    return shipments


# ---------------------------------------------------------------------------
# Derive retry_count tu events
# ---------------------------------------------------------------------------


def derive_retry_count(
    shipments: pl.DataFrame,
    events_cleaned: pl.DataFrame,
) -> pl.DataFrame:
    """Dem so lan OUT_FOR_DELIVERY (retry) moi shipment tu events da lam sach.

    retry_count = so lan OUT_FOR_DELIVERY - 1 (lan dau khong tinh retry)
    Neu chi co 1 OUT_FOR_DELIVERY thi retry_count = 0.

    Args:
        shipments: Bang fct_shipments
        events_cleaned: Bang events da deduplicate

    Returns:
        fct_shipments voi cot retry_count duoc them
    """
    # Dem so lan OUT_FOR_DELIVERY moi shipment
    ofd_counts = (
        events_cleaned.filter(pl.col("event_code") == "OUT_FOR_DELIVERY")
        .group_by("shipment_id")
        .agg(pl.len().alias("_ofd_count"))
    )

    shipments = shipments.join(ofd_counts, on="shipment_id", how="left")

    # retry_count = max(0, ofd_count - 1), null -> 0
    shipments = shipments.with_columns(
        pl.when(pl.col("_ofd_count").is_null())
        .then(0)
        .otherwise(pl.when(pl.col("_ofd_count") <= 1).then(0).otherwise(pl.col("_ofd_count") - 1))
        .alias("retry_count")
    )

    shipments = shipments.drop("_ofd_count")

    return shipments


# ---------------------------------------------------------------------------
# Derive is_sla_breached
# ---------------------------------------------------------------------------


def derive_sla_breach(shipments: pl.DataFrame) -> pl.DataFrame:
    """Tinh is_sla_breached so sanh lead_time_hours voi sla_commit_hours.

    is_sla_breached = true neu lead_time_hours > sla_commit_hours
    Chi ap dung cho shipment khong bi cancelled (final_outcome != 'cancelled').
    Shipment cancelled khong tinh SLA breach.

    Args:
        shipments: Bang fct_shipments (can co lead_time_hours, sla_commit_hours, final_outcome)

    Returns:
        fct_shipments voi cot is_sla_breached duoc cap nhat
    """
    shipments = shipments.with_columns(
        pl.when(pl.col("final_outcome") == "cancelled")
        .then(False)  # Cancelled khong tinh breach
        .when(pl.col("lead_time_hours").is_null())
        .then(None)  # Khong co outcome time thi null
        .otherwise(pl.col("lead_time_hours") > pl.col("sla_commit_hours"))
        .alias("is_sla_breached")
    )

    return shipments


# ---------------------------------------------------------------------------
# Derive attempt_count va is_first_attempt_success
# ---------------------------------------------------------------------------


def derive_attempt_metrics(
    shipments: pl.DataFrame,
    attempts_cleaned: pl.DataFrame | None,
    events_cleaned: pl.DataFrame | None,
) -> pl.DataFrame:
    """Tinh attempt_count va is_first_attempt_success.

    Neu co fct_delivery_attempts (da clean):
    - attempt_count = so dong attempts cua shipment
    - is_first_attempt_success = True khi final_outcome = 'delivered' AND attempt_count = 1

    Neu khong co fct_delivery_attempts nhung co events:
    - attempt_count = so lan OUT_FOR_DELIVERY
    - is_first_attempt_success = True khi final_outcome = 'delivered' AND attempt_count = 1

    Args:
        shipments: Bang fct_shipments
        attempts_cleaned: Bang fct_delivery_attempts (co the None)
        events_cleaned: Bang events da deduplicate (co the None)

    Returns:
        fct_shipments voi cot attempt_count va is_first_attempt_success
    """
    if attempts_cleaned is not None and attempts_cleaned.height > 0:
        # Dem so attempts tu bang attempts
        attempt_counts = attempts_cleaned.group_by("shipment_id").agg(
            pl.len().alias("attempt_count")
        )
        shipments = shipments.join(attempt_counts, on="shipment_id", how="left")
        shipments = shipments.with_columns(pl.col("attempt_count").fill_null(0))
    elif events_cleaned is not None and events_cleaned.height > 0:
        # Fallback: dem so lan OUT_FOR_DELIVERY
        ofd_counts = (
            events_cleaned.filter(pl.col("event_code") == "OUT_FOR_DELIVERY")
            .group_by("shipment_id")
            .agg(pl.len().alias("attempt_count"))
        )
        shipments = shipments.join(ofd_counts, on="shipment_id", how="left")
        shipments = shipments.with_columns(pl.col("attempt_count").fill_null(0))
    # else: giu nguyen attempt_count tu raw (da co san tu generator)

    # Tinh is_first_attempt_success
    shipments = shipments.with_columns(
        ((pl.col("final_outcome") == "delivered") & (pl.col("attempt_count") == 1)).alias(
            "is_first_attempt_success"
        )
    )

    return shipments


# ---------------------------------------------------------------------------
# Ham chinh — chay toan bo transform pipeline
# ---------------------------------------------------------------------------


def run_transform(root: Path) -> dict[str, pl.DataFrame]:
    """Chay toan bo transform pipeline.

    Thu tu xu ly:
    1. Doc tat ca raw parquet
    2. Deduplicate tracking events
    3. Rebuild shipment status tu events
    4. Derive lead_time_hours
    5. Derive attempt metrics (attempt_count, is_first_attempt_success)
    6. Derive retry_count
    7. Derive is_sla_breached
    8. Xuat tat ca bang ra data/processed/

    Args:
        root: Thu muc goc project

    Returns:
        Dict ten bang -> DataFrame da xu ly
    """
    raw_dir, processed_dir = _resolve_paths(root)
    processed_dir.mkdir(parents=True, exist_ok=True)

    # ---- Doc tat ca raw tables ----
    print("Doc raw data tu", raw_dir)

    dim_location = _read_parquet_safe(raw_dir, "dim_location")
    dim_hub = _read_parquet_safe(raw_dir, "dim_hub")
    dim_driver = _read_parquet_safe(raw_dir, "dim_driver")
    dim_seller = _read_parquet_safe(raw_dir, "dim_seller")
    dim_calendar = _read_parquet_safe(raw_dir, "dim_calendar")
    zone_day_context = _read_parquet_safe(raw_dir, "fct_zone_day_context")
    orders = _read_parquet_safe(raw_dir, "fct_orders")
    shipments = _read_parquet_safe(raw_dir, "fct_shipments")
    events = _read_parquet_safe(raw_dir, "fct_tracking_events")
    attempts = _read_parquet_safe(raw_dir, "fct_delivery_attempts")

    # ---- Validate buoc dau: can it nhat orders va shipments ----
    if orders is None:
        raise FileNotFoundError(
            "Khong tim thay data/raw/fct_orders.parquet — can chay make generate truoc."
        )
    if shipments is None:
        raise FileNotFoundError(
            "Khong tim thay data/raw/fct_shipments.parquet — can chay make generate truoc."
        )

    print(f"  fct_orders: {orders.height} dong")
    print(f"  fct_shipments: {shipments.height} dong")

    # ---- Pass-through dimension tables (khong thay doi) ----
    outputs: dict[str, pl.DataFrame | None] = {
        "dim_location": dim_location,
        "dim_hub": dim_hub,
        "dim_driver": dim_driver,
        "dim_seller": dim_seller,
        "dim_calendar": dim_calendar,
        "fct_zone_day_context": zone_day_context,
        "fct_orders": orders,
    }

    # ---- Transform fct_tracking_events ----
    if events is not None:
        print(f"  fct_tracking_events (raw): {events.height} dong")

        # Buoc 1: Deduplicate events
        events_cleaned = deduplicate_events(events)
        dupes_removed = events.height - events_cleaned.height
        print(f"  -> Da loai bo {dupes_removed} duplicate events")

        # Buoc 2: Kiem tra source_sequence_no lien tuc
        # (Da duoc danh lai trong deduplicate_events)
        print(f"  fct_tracking_events (cleaned): {events_cleaned.height} dong")
        outputs["fct_tracking_events"] = events_cleaned
    else:
        print("  fct_tracking_events: chua co (Phase 2.5 chua hoan thanh)")
        events_cleaned = None
        outputs["fct_tracking_events"] = None

    # ---- Pass-through fct_delivery_attempts (neu co) ----
    if attempts is not None:
        print(f"  fct_delivery_attempts: {attempts.height} dong")
        outputs["fct_delivery_attempts"] = attempts
    else:
        print("  fct_delivery_attempts: chua co (Phase 2.5 chua hoan thanh)")
        outputs["fct_delivery_attempts"] = None

    # ---- Transform fct_shipments ----
    print("Xu ly fct_shipments...")

    # Buoc 3: Rebuild shipment status tu events (neu co)
    if events_cleaned is not None and events_cleaned.height > 0:
        shipments = rebuild_shipment_status(shipments, events_cleaned)
        print("  -> Da rebuild shipment_status tu event stream")

    # Buoc 4: Derive lead_time_hours
    shipments = derive_lead_time(shipments, orders)
    # Sau khi tinh lead_time, xoa cot order_created_at phu (da join tu orders)
    if "order_created_at" in shipments.columns:
        # Kiem tra xem co phai cot phu tu join khong (neu raw shipments da co thi giu lai)
        # Raw shipments khong co order_created_at nen cot nay la phu tu join
        shipments = shipments.drop("order_created_at")
    print("  -> Da tinh lead_time_hours")

    # Buoc 5: Derive attempt metrics
    shipments = derive_attempt_metrics(shipments, attempts, events_cleaned)
    print("  -> Da tinh attempt_count va is_first_attempt_success")

    # Buoc 6: Derive retry_count
    if events_cleaned is not None and events_cleaned.height > 0:
        shipments = derive_retry_count(shipments, events_cleaned)
        print("  -> Da tinh retry_count")

    # Buoc 7: Derive is_sla_breached
    shipments = derive_sla_breach(shipments)
    print("  -> Da tinh is_sla_breached")

    outputs["fct_shipments"] = shipments

    # ---- Ghi tat ca ra processed ----
    print(f"\nGhi processed data vao {processed_dir}")
    for name, frame in outputs.items():
        if frame is None:
            continue
        output_path = processed_dir / f"{name}.parquet"
        frame.write_parquet(output_path)
        print(f"  {name}: {frame.height} dong")

    # ---- Bao cao tom tat ----
    print("\n=== Tom tat transform ===")
    print(f"  Shipment rows: {shipments.height}")
    if "lead_time_hours" in shipments.columns:
        non_null_lead = shipments.filter(pl.col("lead_time_hours").is_not_null()).height
        print(f"  lead_time_hours populated: {non_null_lead}/{shipments.height}")
    if "is_sla_breached" in shipments.columns:
        breached = shipments.filter(pl.col("is_sla_breached") == True).height  # noqa: E712
        non_cancelled = shipments.filter(pl.col("final_outcome") != "cancelled").height
        pct = (breached / non_cancelled * 100) if non_cancelled > 0 else 0
        print(f"  SLA breached: {breached}/{non_cancelled} ({pct:.1f}%)")
    if "is_first_attempt_success" in shipments.columns:
        fas = shipments.filter(pl.col("is_first_attempt_success") == True).height  # noqa: E712
        delivered = shipments.filter(pl.col("final_outcome") == "delivered").height
        pct = (fas / delivered * 100) if delivered > 0 else 0
        print(f"  First attempt success: {fas}/{delivered} ({pct:.1f}%)")
    if events_cleaned is not None:
        dupes_in_source = (
            events.filter(pl.col("is_duplicate_injected")).height if events is not None else 0
        )
        print(f"  Duplicate events removed: {dupes_in_source}")

    return {k: v for k, v in outputs.items() if v is not None}


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Transform raw HCMC delivery data — dedup, derive metrics, enrich."
    )
    parser.add_argument(
        "--root",
        default=".",
        help="Thu muc goc project (chua config/ va data/). Mac dinh: .",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    root = Path(args.root).resolve()
    run_transform(root)


if __name__ == "__main__":
    main()
