"""Sinh fct_tracking_events tu shipment paths, ton trong event lifecycle.

Module nay doc fct_shipments va fct_delivery_attempts (neu co),
sinh ra bang fct_tracking_events theo dung lifecycle quy dinh
trong docs/generation-rules.md section 8 va docs/schema-spec.md section 5.4.
"""

from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone
from pathlib import Path  # noqa: TC003 — Path dung o runtime
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import polars as pl

from .config import get_project_paths, load_yaml

try:
    LOCAL_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
except ZoneInfoNotFoundError:
    LOCAL_TZ = timezone(timedelta(hours=7), name="Asia/Ho_Chi_Minh")


# --- Event group mapping ---
_EVENT_GROUPS: dict[str, str] = {
    "ORDER_CREATED": "pickup",
    "PICKUP_SUCCESS": "pickup",
    "PICKUP_DELAYED": "pickup",
    "ARRIVED_SORT_HUB": "hub",
    "DEPARTED_SORT_HUB": "hub",
    "ARRIVED_DELIVERY_HUB": "hub",
    "DELAYED_AT_HUB": "hub",
    "OUT_FOR_DELIVERY": "delivery",
    "DELIVERY_FAILED": "delivery",
    "DELIVERED": "delivery",
    "RETURN_INITIATED": "return",
    "RETURNED_TO_SELLER": "return",
    "CANCELLED_BY_CUSTOMER": "pickup",
    "CANCELLED_BY_SELLER": "pickup",
    "CANCELLED_IN_TRANSIT": "pickup",
}

# --- Mo ta event bang tieng Viet, nhieu bien the ---
_EVENT_DESCS: dict[str, list[str]] = {
    "ORDER_CREATED": [
        "Don hang da duoc tao",
        "Tao don hang thanh cong",
        "Don hang moi duoc khoi tao",
    ],
    "PICKUP_SUCCESS": [
        "Lay hang thanh cong",
        "Da lay hang tu nguoi gui",
        "Pickup hang hoa thanh cong",
    ],
    "PICKUP_DELAYED": [
        "Cham lay hang",
        "Lay hang bi tre",
        "Chua the lay hang dung gio",
    ],
    "ARRIVED_SORT_HUB": [
        "Den tram phan loai",
        "Hang da den sort hub",
        "Nhap tram phan loai thanh cong",
    ],
    "DEPARTED_SORT_HUB": [
        "Roi tram phan loai",
        "Hang da xuat khoi sort hub",
        "Xuat tram phan loai thanh cong",
    ],
    "ARRIVED_DELIVERY_HUB": [
        "Den tram giao hang",
        "Hang da den hub giao",
        "Nhap hub giao hang thanh cong",
    ],
    "DELAYED_AT_HUB": [
        "Ton dong tai hub",
        "Hang bi tre tai hub giao",
        "Xu ly cham tai tram giao hang",
    ],
    "OUT_FOR_DELIVERY": [
        "Dang giao hang",
        "Tai xe dang giao hang den ban",
        "Don hang dang duoc van chuyen den dia chi",
    ],
    "DELIVERY_FAILED": [
        "Giao hang that bai",
        "Khong giao duoc hang",
        "Giao hang khong thanh cong",
    ],
    "DELIVERED": [
        "Giao hang thanh cong",
        "Giao hang thanh cong den khach hang",
        "Hoan tat giao hang",
    ],
    "RETURN_INITIATED": [
        "Bat dau quy trinh hoan hang",
        "Yeu cau hoan hang ve nguoi gui",
        "Khoi tao hoan hang",
    ],
    "RETURNED_TO_SELLER": [
        "Hoan hang thanh cong ve nguoi gui",
        "Hang da tra ve shop",
        "Hoan tat hoan hang",
    ],
    "CANCELLED_BY_CUSTOMER": [
        "Khach hang da huy don",
        "Don bi huy boi khach hang",
        "Khach huy don hang",
    ],
    "CANCELLED_BY_SELLER": [
        "Shop da huy don",
        "Don bi huy boi nguoi ban",
        "Nguoi ban huy don hang",
    ],
    "CANCELLED_IN_TRANSIT": [
        "Don bi huy trong qua trinh van chuyen",
        "Huy don hang dang van chuyen",
        "Don hang bi huy khi dang giao",
    ],
}

# --- Failure reason detail bang tieng Viet ---
_FAILURE_REASON_DETAILS: dict[str, list[str]] = {
    "customer_unreachable": [
        "Khong lien he duoc khach hang",
        "Khach hang khong nghe may",
        "So dien thoai khach hang khong phuc vu",
    ],
    "customer_rescheduled": [
        "Khach hang yeu cau doi lich giao",
        "Khach dat lich giao lai",
        "Khach yeu cau giao vao thoi diem khac",
    ],
    "customer_refused": [
        "Khach hang tu cho nhan hang",
        "Khach khong dong y nhan don",
        "Khach tu cho nhan don hang",
    ],
    "incorrect_address": [
        "Dia chi giao hang khong chinh xac",
        "Thong tin dia chi sai",
        "Dia chi khong khop voi khu vuc",
    ],
    "address_not_found": [
        "Khong tim thay dia chi giao hang",
        "Dia chi giao khong ton tai",
        "Khong xac dinh duoc vi tri giao",
    ],
    "insufficient_cod_cash": [
        "Khach hang khong du tien COD",
        "Khach chua chuan bi du tien mat",
        "So tien COD khach mang khong du",
    ],
    "bad_weather": [
        "Mua lon khong the giao hang",
        "Thoi tiet xau anh huong giao hang",
        "Dieu kien thoi tiet khong cho phep giao",
    ],
    "hub_overcapacity": [
        "Hub qua tai khong xu ly kip",
        "Tram giao hang qua dong don",
        "Hub bi mat can bang cong suat",
    ],
    "damaged_parcel": [
        "Hang bi hong truoc khi giao",
        "Kien hang bi hu hong",
        "Hang hoa bi hu hong trong van chuyen",
    ],
}


def _pick_desc(event_code: str, rng: random.Random) -> str:
    """Chon ngau nhien mot mo ta tu danh sach bien the."""
    variants = _EVENT_DESCS.get(event_code, [event_code])
    return rng.choice(variants)


def _pick_failure_detail(failure_reason_code: str, rng: random.Random) -> str:
    """Chon ngau nhien mo ta chi tiet ly do that bai."""
    variants = _FAILURE_REASON_DETAILS.get(failure_reason_code, [failure_reason_code])
    return rng.choice(variants)


def _random_timedelta(
    min_hours: float,
    max_hours: float,
    rng: random.Random,
) -> timedelta:
    """Sinh khoang thoi gian ngau nhien trong pham vi [min_hours, max_hours]."""
    return timedelta(hours=rng.uniform(min_hours, max_hours))


def _clamp_after(
    candidate: datetime,
    after: datetime,
    rng: random.Random,
    min_gap_minutes: float = 5.0,
    max_gap_hours: float = 2.0,
) -> datetime:
    """Dam bao candidate >= after. Neu khong, dich chuyen len mot khoang ngau nhien."""
    if candidate >= after:
        return candidate
    gap = timedelta(minutes=rng.uniform(min_gap_minutes, max_gap_hours * 60))
    return after + gap


def _make_ingested_at(
    event_time: datetime,
    rng: random.Random,
    is_delayed_context: bool = False,
) -> datetime:
    """Tao ingested_at >= event_time. Delayed ingestion do dirty_data.py xu ly."""
    delay = timedelta(minutes=rng.uniform(0.0, 3.0))
    return event_time + delay


def _interpolate_timestamp(
    anchor_before: datetime,
    anchor_after: datetime,
    rng: random.Random,
    position_hint: float = 0.5,
) -> datetime:
    """Noi suy timestamp giua hai moc, voi vi tri ngau nhien xung quanh position_hint."""
    total_seconds = (anchor_after - anchor_before).total_seconds()
    if total_seconds <= 0:
        return anchor_after
    # Them ngau nhien xung quanh vi tri goi y
    offset_fraction = _bounded(position_hint + rng.uniform(-0.15, 0.15), 0.1, 0.9)
    offset = total_seconds * offset_fraction
    return anchor_before + timedelta(seconds=offset)


def _bounded(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


def _to_local_tz(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=LOCAL_TZ)
    return dt.astimezone(LOCAL_TZ)


# ---------------------------------------------------------------------------
# Core logic: sinh event sequence cho tung shipment
# ---------------------------------------------------------------------------


def _build_events_for_shipment(
    shipment: dict[str, Any],
    order_created_at: datetime,
    attempts_by_shipment: dict[str, list[dict[str, Any]]] | None,
    rng: random.Random,
    same_hub_skip_sort: bool,
) -> list[dict[str, Any]]:
    """Sinh danh sach tracking events cho mot shipment.

    Args:
        shipment: mot dong tu fct_shipments
        order_created_at: thoi diem tao don tu fct_orders
        attempts_by_shipment: map shipment_id -> list[attempts] (co the None)
        rng: bo sinh so ngau nhien xac dinh

    Returns:
        danh sach cac event dict, chua co event_id va source_sequence_no
    """
    shipment_id = shipment["shipment_id"]
    pickup_hub_id = shipment["pickup_hub_id"]
    delivery_hub_id = shipment["delivery_hub_id"]
    driver_id = shipment["assigned_driver_id"]
    final_outcome = shipment["final_outcome"]
    skip_sort = same_hub_skip_sort and pickup_hub_id == delivery_hub_id

    # Lay timestamps anchor tu shipment
    pickup_time = _to_local_tz(shipment.get("pickup_time"))
    first_hub_in_time = _to_local_tz(shipment.get("first_hub_in_time"))
    delivery_hub_in_time = _to_local_tz(shipment.get("delivery_hub_in_time"))
    # first_out_for_delivery_time khong dung truc tiep o day — chi can cho attempts.py
    delivered_time = _to_local_tz(shipment.get("delivered_time"))
    returned_time = _to_local_tz(shipment.get("returned_time"))
    cancelled_time = _to_local_tz(shipment.get("cancelled_time"))
    cancellation_stage = shipment.get("cancellation_stage")
    attempt_count = shipment.get("attempt_count", 0)

    # Kiem tra context co the bi delayed
    rain = shipment.get("rain_intensity_at_last_mile", "none")
    hub_load = shipment.get("hub_load_ratio_at_dispatch", 1.0)
    is_delayed_context = rain == "heavy" or hub_load > 1.05

    events: list[dict[str, Any]] = []
    # Timestamp truoc do de dam bao tinh tang dan
    last_ts = order_created_at

    def _add_event(
        event_code: str,
        event_time: datetime,
        *,
        hub_id: str | None = None,
        driver_id_val: str | None = None,
        attempt_no: int | None = None,
        failure_reason_code: str | None = None,
        failure_reason_detail: str | None = None,
        is_system_generated: bool = True,
    ) -> None:
        """Them mot event vao danh sach, tu dong tinh ingested_at."""
        nonlocal last_ts
        # Dam bao timestamp tang dan
        event_time = _clamp_after(event_time, last_ts, rng, min_gap_minutes=1.0, max_gap_hours=0.5)
        ingested_at = _make_ingested_at(event_time, rng, is_delayed_context)
        event_date = event_time.date()

        events.append(
            {
                "shipment_id": shipment_id,
                "event_time": event_time,
                "ingested_at": ingested_at,
                "event_code": event_code,
                "event_group": _EVENT_GROUPS.get(event_code, "hub"),
                "event_desc": _pick_desc(event_code, rng),
                "hub_id": hub_id,
                "driver_id": driver_id_val,
                "attempt_no": attempt_no,
                "failure_reason_code": failure_reason_code,
                "failure_reason_detail": failure_reason_detail,
                "is_system_generated": is_system_generated,
                "is_duplicate_injected": False,
                "event_date": event_date,
            }
        )
        last_ts = event_time

    # --- EVENT 1: ORDER_CREATED (luon co) ---
    _add_event("ORDER_CREATED", order_created_at)

    # ======================================================================
    # Cancellation flow
    # ======================================================================
    if final_outcome == "cancelled":
        if cancellation_stage == "pre_pickup":
            # ORDER_CREATED -> CANCELLED_BY_CUSTOMER hoac CANCELLED_BY_SELLER
            if cancelled_time is None:
                return events
            cancel_code = rng.choice(
                ["CANCELLED_BY_CUSTOMER", "CANCELLED_BY_CUSTOMER", "CANCELLED_BY_SELLER"]
            )
            _add_event(cancel_code, cancelled_time)

        elif cancellation_stage == "post_pickup":
            # ORDER_CREATED -> PICKUP_SUCCESS -> CANCELLED_IN_TRANSIT
            if pickup_time is None or cancelled_time is None:
                return events
            _add_event(
                "PICKUP_SUCCESS", pickup_time, hub_id=pickup_hub_id, is_system_generated=False
            )
            _add_event("CANCELLED_IN_TRANSIT", cancelled_time)

        elif cancellation_stage == "in_transit":
            # ORDER_CREATED -> PICKUP_SUCCESS -> (co the ARRIVED_SORT_HUB) -> CANCELLED_IN_TRANSIT
            if pickup_time is None or cancelled_time is None:
                return events
            _add_event(
                "PICKUP_SUCCESS", pickup_time, hub_id=pickup_hub_id, is_system_generated=False
            )

            if first_hub_in_time is not None and not skip_sort:
                _add_event(
                    "ARRIVED_SORT_HUB",
                    first_hub_in_time,
                    hub_id=_get_sort_hub_id(pickup_hub_id, delivery_hub_id),
                )
                # Co the co DEPARTED_SORT_HUB truoc khi huy
                if cancelled_time and cancelled_time > first_hub_in_time + timedelta(hours=1):
                    departed_time = _clamp_after(
                        first_hub_in_time + timedelta(hours=rng.uniform(0.5, 2.0)),
                        last_ts,
                        rng,
                    )
                    if departed_time < cancelled_time:
                        _add_event(
                            "DEPARTED_SORT_HUB",
                            departed_time,
                            hub_id=_get_sort_hub_id(pickup_hub_id, delivery_hub_id),
                        )

            if (
                delivery_hub_in_time is not None
                and cancelled_time
                and cancelled_time > (delivery_hub_in_time or last_ts)
            ):
                _add_event("ARRIVED_DELIVERY_HUB", delivery_hub_in_time, hub_id=delivery_hub_id)

            _add_event("CANCELLED_IN_TRANSIT", cancelled_time)

        return events

    # ======================================================================
    # Normal flow: pickup
    # ======================================================================
    if pickup_time is None:
        return events
    _add_event("PICKUP_SUCCESS", pickup_time, hub_id=pickup_hub_id, is_system_generated=False)

    # ======================================================================
    # Hub flow (bo qua sort hub neu same hub)
    # ======================================================================
    if not skip_sort and first_hub_in_time is not None:
        sort_hub_id = _get_sort_hub_id(pickup_hub_id, delivery_hub_id)
        _add_event("ARRIVED_SORT_HUB", first_hub_in_time, hub_id=sort_hub_id)

        # DEPARTED_SORT_HUB: nam giua first_hub_in_time va delivery_hub_in_time
        if delivery_hub_in_time is not None:
            departed_time = _interpolate_timestamp(
                first_hub_in_time, delivery_hub_in_time, rng, position_hint=0.4
            )
            _add_event("DEPARTED_SORT_HUB", departed_time, hub_id=sort_hub_id)

    # ARRIVED_DELIVERY_HUB
    if delivery_hub_in_time is not None:
        _add_event("ARRIVED_DELIVERY_HUB", delivery_hub_in_time, hub_id=delivery_hub_id)

    # ======================================================================
    # Delivery attempts
    # ======================================================================
    # Lay attempt data neu co
    shipment_attempts = (attempts_by_shipment or {}).get(shipment_id, [])
    # Sap xep attempts theo attempt_no
    shipment_attempts_sorted = sorted(shipment_attempts, key=lambda a: a.get("attempt_no", 0))
    attempts_info_available = len(shipment_attempts_sorted) > 0

    if final_outcome == "delivered":
        # Phan bo thoi gian giua delivery_hub_in_time va delivered_time
        hub_in = delivery_hub_in_time or last_ts
        end_time = delivered_time or (last_ts + timedelta(hours=4))

        for attempt_idx in range(attempt_count):
            attempt_no = attempt_idx + 1
            is_last_attempt = attempt_idx == attempt_count - 1

            # Lay thong tin attempt tu delivery_attempts (neu co)
            attempt_info = None
            if attempts_info_available and attempt_idx < len(shipment_attempts_sorted):
                attempt_info = shipment_attempts_sorted[attempt_idx]

            # Tinh khoang thoi gian cho attempt nay
            if is_last_attempt:
                # Attempt cuoi: giao thanh cong
                attempt_start = (
                    _interpolate_timestamp(
                        hub_in, end_time, rng, position_hint=0.6 + attempt_idx * 0.1
                    )
                    if attempt_idx == 0
                    else _clamp_after(
                        last_ts + _random_timedelta(2.0, 10.0, rng),
                        hub_in,
                        rng,
                    )
                )
                attempt_end = _clamp_after(end_time, attempt_start, rng)

                _add_event(
                    "OUT_FOR_DELIVERY",
                    attempt_start,
                    hub_id=delivery_hub_id,
                    driver_id_val=driver_id,
                    attempt_no=attempt_no,
                    is_system_generated=False,
                )
                _add_event(
                    "DELIVERED",
                    attempt_end,
                    hub_id=delivery_hub_id,
                    driver_id_val=driver_id,
                    attempt_no=attempt_no,
                    is_system_generated=True,
                )
            else:
                # Attempt trung gian: giao that bai
                if attempt_idx == 0:
                    attempt_start = _clamp_after(
                        hub_in + _random_timedelta(1.0, 4.0, rng),
                        last_ts,
                        rng,
                    )
                else:
                    # Attempt sau: cach attempt truoc khoang 8-20 tieng (sang ngay hom sau)
                    attempt_start = _clamp_after(
                        last_ts + _random_timedelta(8.0, 20.0, rng),
                        last_ts,
                        rng,
                    )

                failure_time = attempt_start + _random_timedelta(0.5, 3.0, rng)
                failure_time = _clamp_after(failure_time, attempt_start, rng)

                # Lay failure reason tu attempt data neu co
                fail_code = None
                fail_detail = None
                if attempt_info and attempt_info.get("attempt_result") == "failed":
                    fail_code = attempt_info.get("failure_reason_code")
                    if fail_code:
                        fail_detail = _pick_failure_detail(fail_code, rng)

                _add_event(
                    "OUT_FOR_DELIVERY",
                    attempt_start,
                    hub_id=delivery_hub_id,
                    driver_id_val=driver_id,
                    attempt_no=attempt_no,
                    is_system_generated=False,
                )
                _add_event(
                    "DELIVERY_FAILED",
                    failure_time,
                    hub_id=delivery_hub_id,
                    driver_id_val=driver_id,
                    attempt_no=attempt_no,
                    failure_reason_code=fail_code,
                    failure_reason_detail=fail_detail,
                    is_system_generated=True,
                )

    elif final_outcome == "rts":
        # RTS: tat ca attempt deu that bai, sau do return
        hub_in = delivery_hub_in_time or last_ts
        end_time = returned_time or (last_ts + timedelta(hours=72))

        for attempt_idx in range(attempt_count):
            attempt_no = attempt_idx + 1

            attempt_info = None
            if attempts_info_available and attempt_idx < len(shipment_attempts_sorted):
                attempt_info = shipment_attempts_sorted[attempt_idx]

            if attempt_idx == 0:
                attempt_start = _clamp_after(
                    hub_in + _random_timedelta(1.0, 4.0, rng),
                    last_ts,
                    rng,
                )
            else:
                # Attempt sau: cach attempt truoc khoang 8-24 tieng
                attempt_start = _clamp_after(
                    last_ts + _random_timedelta(8.0, 24.0, rng),
                    last_ts,
                    rng,
                )

            failure_time = attempt_start + _random_timedelta(0.5, 3.0, rng)
            failure_time = _clamp_after(failure_time, attempt_start, rng)

            fail_code = None
            fail_detail = None
            if attempt_info and attempt_info.get("attempt_result") == "failed":
                fail_code = attempt_info.get("failure_reason_code")
                if fail_code:
                    fail_detail = _pick_failure_detail(fail_code, rng)

            _add_event(
                "OUT_FOR_DELIVERY",
                attempt_start,
                hub_id=delivery_hub_id,
                driver_id_val=driver_id,
                attempt_no=attempt_no,
                is_system_generated=False,
            )
            _add_event(
                "DELIVERY_FAILED",
                failure_time,
                hub_id=delivery_hub_id,
                driver_id_val=driver_id,
                attempt_no=attempt_no,
                failure_reason_code=fail_code,
                failure_reason_detail=fail_detail,
                is_system_generated=True,
            )

        # Return flow sau tat ca attempt that bai
        return_initiated_time = _clamp_after(
            last_ts + _random_timedelta(1.0, 6.0, rng),
            last_ts,
            rng,
        )
        _add_event("RETURN_INITIATED", return_initiated_time, hub_id=delivery_hub_id)

        returned_to_seller_time = _clamp_after(
            return_initiated_time + _random_timedelta(6.0, 24.0, rng),
            last_ts,
            rng,
        )
        if returned_time:
            returned_to_seller_time = _clamp_after(returned_time, last_ts, rng)
        _add_event("RETURNED_TO_SELLER", returned_to_seller_time, hub_id=delivery_hub_id)

    return events


def _get_sort_hub_id(pickup_hub_id: str, delivery_hub_id: str) -> str:
    """Xac dinh sort hub tu hub config.

    Luu y: trong events.py, ham nay chi dung gia tri mac dinh.
    Sort hub thuc te duoc doc tu hub-routing.yaml trong build_tracking_events().
    """
    # Gia tri mac dinh, se bi override boi sort_hub_lookup
    if delivery_hub_id in ("HUB-DEL-01", "HUB-DEL-02", "HUB-DEL-03", "HUB-DEL-04"):
        return "HUB-SORT-01"
    return "HUB-SORT-02"


def _build_sort_hub_lookup(routing_config: dict[str, Any]) -> dict[str, str]:
    """Xay dung lookup delivery_hub_id -> sort_hub_id tu config."""
    return dict(routing_config.get("sort_hub_by_delivery_hub", {}))


def build_tracking_events(
    shipments_df: pl.DataFrame,
    orders_df: pl.DataFrame,
    attempts_df: pl.DataFrame | None = None,
    root: Path | None = None,
    seed: int = 20260417,
) -> pl.DataFrame:
    """Sinh bang fct_tracking_events tu shipment paths.

    Args:
        shipments_df: bang fct_shipments
        orders_df: bang fct_orders (can order_created_at)
        attempts_df: bang fct_delivery_attempts (optional, co the None)
        root: thu muc goc project de doc config
        seed: seed cho bo sinh so ngau nhien (xac dinh)

    Returns:
        pl.DataFrame voi schema theo docs/schema-spec.md section 5.4
    """
    rng = random.Random(seed + 83)

    # Doc routing config de lay sort hub mapping
    if root is not None:
        paths = get_project_paths(root)
        routing_config = load_yaml(paths.hub_routing_config)
    else:
        routing_config = {"sort_hub_by_delivery_hub": {}, "same_hub_skip_sort": True}

    sort_hub_lookup = _build_sort_hub_lookup(routing_config)
    same_hub_skip_sort = bool(routing_config.get("same_hub_skip_sort", True))

    # Build order_created_at lookup: order_id -> order_created_at
    order_created_at_map: dict[str, datetime] = {}
    for row in orders_df.select(["order_id", "order_created_at"]).iter_rows(named=True):
        local_ts = _to_local_tz(row["order_created_at"])
        if local_ts is not None:
            order_created_at_map[row["order_id"]] = local_ts

    # Build attempts lookup: shipment_id -> list[attempts]
    attempts_by_shipment: dict[str, list[dict[str, Any]]] = {}
    if attempts_df is not None and attempts_df.height > 0:
        for row in attempts_df.iter_rows(named=True):
            sid = row["shipment_id"]
            attempts_by_shipment.setdefault(sid, []).append(row)

    # Xu ly tung shipment va sinh events
    all_events: list[dict[str, Any]] = []
    event_counter = 0

    # Override _get_sort_hub_id bang lookup tu config
    def _resolve_sort_hub(delivery_hub_id: str) -> str:
        return sort_hub_lookup.get(delivery_hub_id, "HUB-SORT-01")

    shipments_list = shipments_df.to_dicts()
    for shipment in shipments_list:
        order_id = shipment["order_id"]
        created_at = order_created_at_map.get(order_id)
        if created_at is None:
            # Fallback: dung shipment_date lam moc
            shipment_date = shipment.get("shipment_date")
            if shipment_date is not None:
                created_at = datetime.combine(shipment_date, datetime.min.time(), tzinfo=LOCAL_TZ)
            else:
                continue  # Bo qua shipment khong co order_created_at va shipment_date

        # Override sort hub resolution cho shipment nay
        delivery_hub_id = shipment["delivery_hub_id"]

        # Build events cho shipment
        shipment_events = _build_events_for_shipment(
            shipment=shipment,
            order_created_at=created_at,
            attempts_by_shipment=attempts_by_shipment,
            rng=rng,
            same_hub_skip_sort=same_hub_skip_sort,
        )

        # Gan sort hub ID dung tu config cho cac event hub
        for evt in shipment_events:
            if (
                evt.get("event_code") in ("ARRIVED_SORT_HUB", "DEPARTED_SORT_HUB")
                and evt.get("hub_id") is not None
            ):
                evt["hub_id"] = _resolve_sort_hub(delivery_hub_id)

            # Gan event_id va source_sequence_no
            event_counter += 1
            evt["event_id"] = f"EVT-{event_counter:07d}"
            evt["source_sequence_no"] = (
                len([e for e in shipment_events[: shipment_events.index(evt)] if True]) + 1
            )

        all_events.extend(shipment_events)

    # Sap xep lai source_sequence_no cho tung shipment (co the lech do logic)
    # Group by shipment_id va re-number
    if not all_events:
        return _empty_events_df()

    # Tinh source_sequence_no chinh xac cho tung shipment
    shipment_event_count: dict[str, int] = {}
    for evt in all_events:
        sid = evt["shipment_id"]
        shipment_event_count[sid] = shipment_event_count.get(sid, 0) + 1
        evt["source_sequence_no"] = shipment_event_count[sid]

    # Xay dung DataFrame
    df = pl.DataFrame(all_events, infer_schema_length=max(len(all_events), 100))

    # Cast kieu du lieu cho chinh xac
    df = df.with_columns(
        [
            pl.col("event_time").cast(pl.Datetime("us", "Asia/Ho_Chi_Minh")),
            pl.col("ingested_at").cast(pl.Datetime("us", "Asia/Ho_Chi_Minh")),
            pl.col("event_date").cast(pl.Date),
            pl.col("source_sequence_no").cast(pl.Int32),
            pl.col("attempt_no").cast(pl.Int32),
            pl.col("is_system_generated").cast(pl.Boolean),
            pl.col("is_duplicate_injected").cast(pl.Boolean),
        ]
    )

    return df


def _empty_events_df() -> pl.DataFrame:
    """Tao DataFrame trong voi dung schema."""
    return pl.DataFrame(
        {
            "event_id": pl.Series([], dtype=pl.Utf8),
            "shipment_id": pl.Series([], dtype=pl.Utf8),
            "event_time": pl.Series([], dtype=pl.Datetime("us", "Asia/Ho_Chi_Minh")),
            "ingested_at": pl.Series([], dtype=pl.Datetime("us", "Asia/Ho_Chi_Minh")),
            "event_code": pl.Series([], dtype=pl.Utf8),
            "event_group": pl.Series([], dtype=pl.Utf8),
            "event_desc": pl.Series([], dtype=pl.Utf8),
            "hub_id": pl.Series([], dtype=pl.Utf8),
            "driver_id": pl.Series([], dtype=pl.Utf8),
            "attempt_no": pl.Series([], dtype=pl.Int32),
            "failure_reason_code": pl.Series([], dtype=pl.Utf8),
            "failure_reason_detail": pl.Series([], dtype=pl.Utf8),
            "is_system_generated": pl.Series([], dtype=pl.Boolean),
            "is_duplicate_injected": pl.Series([], dtype=pl.Boolean),
            "source_sequence_no": pl.Series([], dtype=pl.Int32),
            "event_date": pl.Series([], dtype=pl.Date),
        }
    )
