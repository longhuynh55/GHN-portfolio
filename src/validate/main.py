from __future__ import annotations

import argparse
from pathlib import Path

import polars as pl


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate generated raw parquet outputs.")
    parser.add_argument("--root", default=".", help="Project root.")
    parser.add_argument(
        "--level", default="raw", choices=["raw", "processed"], help="Validation level."
    )
    return parser.parse_args()


def all_non_null_or_true(frame: pl.DataFrame, outcome: str, column_name: str) -> bool:
    subset = frame.filter(pl.col("final_outcome") == outcome)
    if subset.height == 0:
        return True
    return bool(subset.select(pl.col(column_name).is_not_null().all()).item())


def validate_raw(raw_dir: Path) -> list[tuple[str, bool]]:
    checks: list[tuple[str, bool]] = []

    orders = pl.read_parquet(raw_dir / "fct_orders.parquet")
    shipments = pl.read_parquet(raw_dir / "fct_shipments.parquet")

    # Level 1: co ban
    checks.append(("orders_vs_shipments", orders.height == shipments.height))
    checks.append(
        (
            "cancelled_have_cancelled_time",
            all_non_null_or_true(shipments, "cancelled", "cancelled_time"),
        )
    )
    checks.append(
        (
            "delivered_have_delivered_time",
            all_non_null_or_true(shipments, "delivered", "delivered_time"),
        )
    )
    checks.append(
        ("rts_have_returned_time", all_non_null_or_true(shipments, "rts", "returned_time"))
    )

    # Level 2: events va attempts (neu co)
    events_path = raw_dir / "fct_tracking_events.parquet"
    attempts_path = raw_dir / "fct_delivery_attempts.parquet"

    if events_path.exists():
        events = pl.read_parquet(events_path)
        # Moi shipment phai co it nhat 1 ORDER_CREATED
        shipments_with_created = (
            events.filter(pl.col("event_code") == "ORDER_CREATED")
            .select("shipment_id")
            .unique()
            .height
        )
        checks.append(
            ("all_shipments_have_order_created", shipments_with_created == shipments.height)
        )

        # Shipment delivered phai co DELIVERED event
        delivered_ids = set(
            shipments.filter(pl.col("final_outcome") == "delivered")
            .select("shipment_id")
            .to_series()
            .to_list()
        )
        delivered_event_ids = set(
            events.filter(pl.col("event_code") == "DELIVERED")
            .select("shipment_id")
            .to_series()
            .to_list()
        )
        checks.append(
            (
                "delivered_shipments_have_delivered_event",
                delivered_ids.issubset(delivered_event_ids),
            )
        )

        # Shipment rts phai co RETURN_INITIATED
        rts_ids = set(
            shipments.filter(pl.col("final_outcome") == "rts")
            .select("shipment_id")
            .to_series()
            .to_list()
        )
        rts_event_ids = set(
            events.filter(pl.col("event_code") == "RETURN_INITIATED")
            .select("shipment_id")
            .to_series()
            .to_list()
        )
        checks.append(("rts_shipments_have_return_initiated", rts_ids.issubset(rts_event_ids)))

        # Shipment cancelled phai co cancellation event
        cancelled_ids = set(
            shipments.filter(pl.col("final_outcome") == "cancelled")
            .select("shipment_id")
            .to_series()
            .to_list()
        )
        cancel_events = events.filter(
            pl.col("event_code").is_in(
                ["CANCELLED_BY_CUSTOMER", "CANCELLED_BY_SELLER", "CANCELLED_IN_TRANSIT"]
            )
        )
        cancel_event_ids = set(cancel_events.select("shipment_id").to_series().to_list())
        checks.append(
            ("cancelled_shipments_have_cancel_event", cancelled_ids.issubset(cancel_event_ids))
        )

        # ingested_at >= event_time
        late_ingestion = events.filter(pl.col("ingested_at") < pl.col("event_time")).height
        checks.append(("ingested_at_gte_event_time", late_ingestion == 0))

    if attempts_path.exists():
        attempts = pl.read_parquet(attempts_path)

        # attempt_count khop voi so dong attempts
        attempt_counts = attempts.group_by("shipment_id").agg(pl.len().alias("actual_attempts"))
        joined = shipments.join(attempt_counts, on="shipment_id", how="left").with_columns(
            pl.col("actual_attempts").fill_null(0)
        )
        mismatch = joined.filter(pl.col("attempt_count") != pl.col("actual_attempts")).height
        checks.append(("attempt_count_matches_rows", mismatch == 0))

        # delivered_time khong nho hon first_out_for_delivery_time
        if events_path.exists():
            first_ofd = (
                events.filter(pl.col("event_code") == "OUT_FOR_DELIVERY")
                .group_by("shipment_id")
                .agg(pl.col("event_time").min().alias("first_ofd_time"))
            )
            delivered_ships = shipments.filter(pl.col("final_outcome") == "delivered").join(
                first_ofd, on="shipment_id", how="inner"
            )
            bad_delivered = delivered_ships.filter(
                pl.col("delivered_time") < pl.col("first_ofd_time")
            ).height
            checks.append(("delivered_time_gte_first_ofd", bad_delivered == 0))

        # is_first_attempt_success chi true khi attempt_count = 1 va delivered
        bad_first = shipments.filter(
            (pl.col("is_first_attempt_success") == True)  # noqa: E712
            & ((pl.col("attempt_count") != 1) | (pl.col("final_outcome") != "delivered"))
        ).height
        checks.append(("first_attempt_success_consistent", bad_first == 0))

    return checks


def validate_processed(processed_dir: Path) -> list[tuple[str, bool]]:
    checks: list[tuple[str, bool]] = []
    # TODO: implement processed-level checks
    return checks


def main() -> None:
    args = parse_args()
    root = Path(args.root).resolve()

    if args.level == "raw":
        data_dir = root / "data" / "raw"
        checks = validate_raw(data_dir)
    else:
        data_dir = root / "data" / "processed"
        checks = validate_processed(data_dir)

    failed = [name for name, passed in checks if not passed]
    for name, passed in checks:
        print(f"{name}: {'OK' if passed else 'FAIL'}")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
