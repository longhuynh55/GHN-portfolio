"""Sinh bang fct_delivery_attempts tu fct_shipments va fct_orders.

Moi shipment co the co 1-3 delivery attempts. Attempt cuoi cung cua shipment
delivered la success, cac attempt con lai co the fail. Shipment RTS toan bo
attempts deu fail. Shipment cancelled (in_transit) co the co 1 attempt failed.

Nguon rule: docs/generation-rules.md section 7
Schema: docs/schema-spec.md section 5.5
"""

from __future__ import annotations

import random
from bisect import bisect_left
from datetime import datetime, time, timedelta, timezone, tzinfo
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import polars as pl

try:
    LOCAL_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
except ZoneInfoNotFoundError:
    LOCAL_TZ = timezone(timedelta(hours=7), name="Asia/Ho_Chi_Minh")


# ---------------------------------------------------------------------------
# Cau truc du lieu va hang so
# ---------------------------------------------------------------------------

# Khung gio giao (generation-rules.md section 7.1)
TIME_WINDOWS: dict[str, tuple[time, time]] = {
    "morning": (time(9, 0), time(11, 30)),
    "afternoon": (time(13, 0), time(16, 30)),
    "evening": (time(17, 30), time(20, 30)),
}

# Thu tu uu tien chon failure reason (generation-rules.md section 7.3)
FAILURE_REASON_GROUPS: dict[str, str] = {
    "customer_unreachable": "customer",
    "customer_rescheduled": "customer",
    "customer_refused": "customer",
    "insufficient_cod_cash": "customer",
    "incorrect_address": "address",
    "address_not_found": "address",
    "hub_overcapacity": "operations",
    "damaged_parcel": "operations",
    "bad_weather": "external",
}

# Trong so co ban cho weighted sampling failure reason (dieu chinh theo context)
_BASE_FAILURE_WEIGHTS: dict[str, float] = {
    "customer_unreachable": 28.0,
    "customer_rescheduled": 18.0,
    "incorrect_address": 10.0,
    "address_not_found": 9.0,
    "insufficient_cod_cash": 7.0,
    "bad_weather": 9.0,
    "hub_overcapacity": 7.0,
    "customer_refused": 7.0,
    "damaged_parcel": 1.5,
}


# ---------------------------------------------------------------------------
# Helper classes
# ---------------------------------------------------------------------------


class WeightedSampler:
    """Sampler theo trong so, dung bisect de chon nhanh."""

    def __init__(self, items: list[Any], weights: list[float]) -> None:
        if not items or len(items) != len(weights):
            raise ValueError("Items va weights phai khac rong va cung do dai.")
        total = 0.0
        self.items = items
        self.cumulative: list[float] = []
        for w in weights:
            total += max(w, 0.0)
            self.cumulative.append(total)
        if total <= 0:
            raise ValueError("Tong trong so phai duong.")
        self.total = total

    def sample(self, rng: random.Random) -> Any:
        target = rng.random() * self.total
        index = bisect_left(self.cumulative, target)
        return self.items[min(index, len(self.items) - 1)]


# ---------------------------------------------------------------------------
# Ham noi bo - tao timestamp trong khung gio
# ---------------------------------------------------------------------------


def _random_time_in_window(
    base_date: Any,
    window_name: str,
    rng: random.Random,
    tzinfo: tzinfo,
) -> datetime:
    """Tao random timestamp trong khung gio giao."""
    start_t, end_t = TIME_WINDOWS[window_name]
    start_dt = datetime.combine(base_date, start_t, tzinfo=tzinfo)
    end_dt = datetime.combine(base_date, end_t, tzinfo=tzinfo)
    delta_seconds = int((end_dt - start_dt).total_seconds())
    return start_dt + timedelta(seconds=rng.randint(0, max(delta_seconds, 60)))


def _pick_time_window(rng: random.Random) -> str:
    """Chon khung gio giao ngau nhien, uu tien morning va afternoon."""
    sampler = WeightedSampler(
        ["morning", "afternoon", "evening"],
        [0.35, 0.40, 0.25],
    )
    return sampler.sample(rng)


def _to_local_tz(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=LOCAL_TZ)
    return dt.astimezone(LOCAL_TZ)


# ---------------------------------------------------------------------------
# Ham noi bo - chon failure reason co context
# ---------------------------------------------------------------------------


def _select_failure_reason(
    rng: random.Random,
    *,
    rain_intensity: str,
    traffic_zone: str,
    hub_load_ratio: float,
    address_quality_score: float,
    is_cod: bool,
    attempt_no: int,
    total_attempts: int,
    customer_available_window: str,
    address_type: str,
    building_restriction_flag: bool,
    time_window: str,
) -> str:
    """Chon failure reason dua tren context cua shipment va attempt.

    Thu tu uu tien theo generation-rules.md section 7.3:
    1. Weather xau + zone traffic cao -> bad_weather
    2. Hub overload -> hub_overcapacity
    3. Address quality thap -> incorrect_address / address_not_found
    4. COD + attempt cuoi ngay -> insufficient_cod_cash
    5. Con lai -> customer_unreachable, customer_rescheduled, customer_refused

    Sau do dieu chinh trong so theo:
    - customer_available_window mismatch voi time_window
    - address_type + building_restriction_flag
    """
    weights = dict(_BASE_FAILURE_WEIGHTS)

    # --- Dieu chinh theo weather + traffic ---
    if rain_intensity in ("heavy", "moderate") and traffic_zone == "high":
        weights["bad_weather"] = 18.0 if rain_intensity == "heavy" else 10.0
    elif rain_intensity == "heavy":
        weights["bad_weather"] = 12.0
    else:
        weights["bad_weather"] = max(1.0, weights["bad_weather"] - 4.0)

    # --- Dieu chinh theo hub load ---
    if hub_load_ratio > 1.10:
        weights["hub_overcapacity"] = 12.0
    elif hub_load_ratio > 1.00:
        weights["hub_overcapacity"] = 8.0
    else:
        weights["hub_overcapacity"] = max(1.0, weights["hub_overcapacity"] - 4.0)

    # --- Dieu chinh theo address quality ---
    if address_quality_score < 0.70:
        weights["incorrect_address"] = 22.0
        weights["address_not_found"] = 18.0
    elif address_quality_score < 0.80:
        weights["incorrect_address"] = 14.0
        weights["address_not_found"] = 12.0
    else:
        weights["incorrect_address"] = max(2.0, weights["incorrect_address"] - 6.0)
        weights["address_not_found"] = max(1.0, weights["address_not_found"] - 5.0)

    # --- Dieu chinh theo COD + last attempt ---
    if is_cod and attempt_no == total_attempts:
        weights["insufficient_cod_cash"] = 14.0
    elif is_cod:
        weights["insufficient_cod_cash"] = 9.0
    else:
        weights["insufficient_cod_cash"] = max(0.5, weights["insufficient_cod_cash"] - 5.0)

    # --- Dieu chinh theo availability mismatch ---
    # Neu customer chi available evening ma attempt la morning/afternoon -> tang fail customer
    if customer_available_window == "evening" and time_window in ("morning", "afternoon"):
        weights["customer_unreachable"] += 15.0
        weights["customer_rescheduled"] += 10.0

    # Neu customer chi available morning ma attempt la evening
    if customer_available_window == "morning" and time_window in ("afternoon", "evening"):
        weights["customer_unreachable"] += 10.0
        weights["customer_rescheduled"] += 8.0

    # --- Dieu chinh theo address type ---
    # Office fail nhieu hon sau 18:00 (evening window)
    if address_type == "office" and time_window == "evening":
        weights["customer_unreachable"] += 12.0
        weights["customer_refused"] += 4.0

    # Apartment + building restriction fail nhieu hon giua trua va gio cao diem
    if (
        address_type == "apartment"
        and building_restriction_flag
        and time_window
        in (
            "afternoon",
            "morning",
        )
    ):
        weights["customer_unreachable"] += 8.0
        weights["customer_rescheduled"] += 5.0

    # --- damaged_parcel luon thap ---
    weights["damaged_parcel"] = max(0.5, weights["damaged_parcel"])

    # Weighted sample tu cac failure reasons
    reasons = list(weights.keys())
    reason_weights = [weights[r] for r in reasons]
    sampler = WeightedSampler(reasons, reason_weights)
    return sampler.sample(rng)


# ---------------------------------------------------------------------------
# Ham noi bo - tinh time_window cho attempt
# ---------------------------------------------------------------------------


def _infer_traffic_zone(shipment: dict[str, Any], orders_lookup: dict[str, dict[str, Any]]) -> str:
    """Lay traffic_zone tu order thong qua delivery_zone -> zone_meta.

    Vi khong co zone_meta o day, su dung fallback dua tren zone name.
    """
    zone = orders_lookup.get(shipment["order_id"], {}).get("delivery_zone", "")
    # Mapping don gian tu zone name -> traffic zone
    high_zones = {"District 1", "District 3", "District 10", "Binh Thanh", "Phu Nhuan"}
    low_zones = {"Nha Be", "Hoc Mon", "Cu Chi"}
    if zone in high_zones:
        return "high"
    elif zone in low_zones:
        return "low"
    return "medium"


# ---------------------------------------------------------------------------
# Ham chinh - build_delivery_attempts
# ---------------------------------------------------------------------------


def build_delivery_attempts(
    shipments_df: pl.DataFrame,
    orders_df: pl.DataFrame,
    seed: int,
) -> pl.DataFrame:
    """Sinh bang fct_delivery_attempts.

    Args:
        shipments_df: Bang fct_shipments (phai co cot attempt_count, final_outcome,
            assigned_driver_id, delivery_hub_id, first_out_for_delivery_time, ...)
        orders_df: Bang fct_orders (phai co cot customer_available_window,
            address_type, building_restriction_flag, payment_type, cod_amount,
            delivery_zone)
        seed: Seed cho random generator, dam bao tinh xac dinh.

    Returns:
        pl.DataFrame voi schema dung fct_delivery_attempts (section 5.5).
    """
    rng = random.Random(seed + 97)

    # Build lookup tu orders
    orders_lookup: dict[str, dict[str, Any]] = {}
    for row in orders_df.to_dicts():
        orders_lookup[row["order_id"]] = row

    # Chi xu ly shipments co first_out_for_delivery_time (khong bi cancel truoc pickup)
    eligible = shipments_df.filter(pl.col("first_out_for_delivery_time").is_not_null())

    attempt_rows: list[dict[str, Any]] = []
    attempt_counter = 0

    for shipment in eligible.to_dicts():
        shipment_id = shipment["shipment_id"]
        order_id = shipment["order_id"]
        attempt_count = shipment["attempt_count"]
        final_outcome = shipment["final_outcome"]
        driver_id = shipment["assigned_driver_id"]
        hub_id = shipment["delivery_hub_id"]
        first_ofd = _to_local_tz(shipment["first_out_for_delivery_time"])
        if first_ofd is None:
            continue  # Bo qua shipment khong co first_ofd (khong xay ra vi da filter)
        delivered_time = _to_local_tz(shipment.get("delivered_time"))
        returned_time = _to_local_tz(shipment.get("returned_time"))
        rain_intensity = shipment.get("rain_intensity_at_last_mile", "none")
        hub_load_ratio = shipment.get("hub_load_ratio_at_dispatch", 1.0)
        outcome_time = delivered_time if final_outcome == "delivered" else returned_time

        # Lay thong tin tu order
        order = orders_lookup.get(order_id, {})
        if not order:
            continue

        customer_window = order.get("customer_available_window", "flexible")
        address_type = order.get("address_type", "townhouse")
        building_restriction = order.get("building_restriction_flag", False)
        payment_type = order.get("payment_type", "prepaid")
        cod_amount = order.get("cod_amount")
        is_cod = payment_type == "COD"
        address_quality = order.get("address_quality_score", 0.85)
        traffic_zone = _infer_traffic_zone(shipment, orders_lookup)

        # Neu attempt_count = 0 thi skip (khong co attempt nao)
        if attempt_count < 1:
            continue

        prev_attempt_start: datetime | None = None

        # Xac dinh ket qua tung attempt
        # Delivered: attempt cuoi = success, cac attempt truoc = failed
        # RTS: tat ca attempts = failed
        # Cancelled (in_transit): 1 attempt = failed
        for attempt_no in range(1, attempt_count + 1):
            attempt_counter += 1

            # Xac dinh result cua attempt nay
            if final_outcome == "delivered":
                if attempt_no == attempt_count:
                    attempt_result = "success"
                else:
                    attempt_result = "failed"
            elif final_outcome == "rts":
                attempt_result = "failed"
            else:
                # cancelled in_transit: chi co 1 attempt va fail
                attempt_result = "failed"

            # Chon khung gio cho attempt
            time_window = _pick_time_window(rng)
            start_time: datetime  # Luon duoc gan trong cac branch duoi

            # Tinh attempt_start_time
            # Attempt 1 bat dau tu first_out_for_delivery_time
            # Cac attempt tiep theo cach nhau 1-2 ngay (hoac cung ngay voi lech gio)
            if attempt_no == 1:
                # Attempt dau tien: dung first_out_for_delivery_time lam moc
                attempt_date = first_ofd.date()
                start_time = _random_time_in_window(attempt_date, time_window, rng, LOCAL_TZ)
                # Dam bao start_time >= first_ofd (neu first_ofd muon hon window)
                if start_time < first_ofd:
                    # Dat start_time = first_ofd + random delay (15-90 phut)
                    delay_minutes = rng.randint(15, 90)
                    start_time = first_ofd + timedelta(minutes=delay_minutes)
                    attempt_date = start_time.date()
                    # Cap nhat lai time_window dua tren gio thuc te
                    hour = start_time.hour
                    if 9 <= hour < 12:
                        time_window = "morning"
                    elif 13 <= hour < 17:
                        time_window = "afternoon"
                    else:
                        time_window = "evening"
            else:
                # Cac attempt tiep theo phai dua tren shipment hien tai, khong duoc leak timeline qua shipment khac
                days_gap = rng.choices([1, 2], weights=[0.75, 0.25], k=1)[0]
                prev_date = (
                    prev_attempt_start.date()
                    if prev_attempt_start is not None
                    else first_ofd.date()
                )
                attempt_date = prev_date + timedelta(days=days_gap)
                start_time = _random_time_in_window(attempt_date, time_window, rng, LOCAL_TZ)

            # Dam bao timeline attempt tang dan trong cung shipment
            if prev_attempt_start is not None:
                lower_bound: datetime = prev_attempt_start + timedelta(minutes=30)
            else:
                lower_bound = first_ofd
            if start_time < lower_bound:
                start_time = lower_bound

            # Dam bao attempts khong vuot qua outcome_time (delivery/return)
            if outcome_time is not None:
                min_tail = timedelta(minutes=10 if attempt_result == "success" else 5)
                remaining_attempts = attempt_count - attempt_no
                reserve_for_remaining = timedelta(hours=remaining_attempts * 2)
                latest_start: datetime = outcome_time - min_tail - reserve_for_remaining
                if latest_start < lower_bound:
                    latest_start = lower_bound
                if start_time > latest_start:
                    start_time = latest_start

            # Tinh attempt_end_time
            end_time: datetime  # Luon duoc gan trong cac branch duoi
            if attempt_result == "success":
                if (
                    final_outcome == "delivered"
                    and delivered_time is not None
                    and attempt_no == attempt_count
                ):
                    end_time = delivered_time
                else:
                    # Success: ket thuc sau 10-45 phut
                    end_time = start_time + timedelta(minutes=rng.randint(10, 45))
            else:
                # Failed: ket thuc sau 5-30 phut (thu giao roi that bai)
                end_time = start_time + timedelta(minutes=rng.randint(5, 30))
                if outcome_time is not None and end_time > outcome_time:
                    end_time = outcome_time
            if end_time < start_time:
                end_time = start_time + timedelta(minutes=1)

            # attempt_date phai dong nhat voi attempt_start_time sau khi clamp
            attempt_date = start_time.date()

            # Failure reason chi cho attempt failed
            failure_reason_code = None
            failure_reason_group = None
            if attempt_result == "failed":
                failure_reason_code = _select_failure_reason(
                    rng,
                    rain_intensity=rain_intensity,
                    traffic_zone=traffic_zone,
                    hub_load_ratio=hub_load_ratio,
                    address_quality_score=address_quality,
                    is_cod=is_cod,
                    attempt_no=attempt_no,
                    total_attempts=attempt_count,
                    customer_available_window=customer_window,
                    address_type=address_type,
                    building_restriction_flag=building_restriction,
                    time_window=time_window,
                )
                failure_reason_group = FAILURE_REASON_GROUPS[failure_reason_code]

            # Cash collected: chi khi success va COD
            cash_collected = None
            if attempt_result == "success" and is_cod and cod_amount is not None:
                cash_collected = round(float(cod_amount), 2)

            # Driver load: random 8-35
            driver_load = rng.randint(8, 35)

            # Weather snapshot: dung rain_intensity_at_last_mile tu shipment
            weather_snapshot = rain_intensity

            # Tao attempt_id
            attempt_id = f"ATT-{attempt_counter:07d}"

            attempt_rows.append(
                {
                    "attempt_id": attempt_id,
                    "shipment_id": shipment_id,
                    "attempt_no": attempt_no,
                    "driver_id": driver_id,
                    "hub_id": hub_id,
                    "attempt_start_time": start_time,
                    "attempt_end_time": end_time,
                    "attempt_result": attempt_result,
                    "failure_reason_code": failure_reason_code,
                    "failure_reason_group": failure_reason_group,
                    "cash_collected_amount": cash_collected,
                    "driver_load_at_attempt": driver_load,
                    "weather_snapshot": weather_snapshot,
                    "attempt_date": attempt_date,
                }
            )

            prev_attempt_start = start_time

    if not attempt_rows:
        # Tra ve DataFrame rong voi dung schema
        return pl.DataFrame(
            {
                "attempt_id": pl.Series([], dtype=pl.Utf8),
                "shipment_id": pl.Series([], dtype=pl.Utf8),
                "attempt_no": pl.Series([], dtype=pl.Int32),
                "driver_id": pl.Series([], dtype=pl.Utf8),
                "hub_id": pl.Series([], dtype=pl.Utf8),
                "attempt_start_time": pl.Series([], dtype=pl.Datetime("us", "Asia/Ho_Chi_Minh")),
                "attempt_end_time": pl.Series([], dtype=pl.Datetime("us", "Asia/Ho_Chi_Minh")),
                "attempt_result": pl.Series([], dtype=pl.Utf8),
                "failure_reason_code": pl.Series([], dtype=pl.Utf8),
                "failure_reason_group": pl.Series([], dtype=pl.Utf8),
                "cash_collected_amount": pl.Series([], dtype=pl.Float64),
                "driver_load_at_attempt": pl.Series([], dtype=pl.Int32),
                "weather_snapshot": pl.Series([], dtype=pl.Utf8),
                "attempt_date": pl.Series([], dtype=pl.Date),
            }
        )

    result = pl.from_dicts(attempt_rows, infer_schema_length=len(attempt_rows))

    # Cast de dam bao kieu dung schema
    result = result.with_columns(
        [
            pl.col("attempt_start_time").cast(pl.Datetime("us", "Asia/Ho_Chi_Minh")),
            pl.col("attempt_end_time").cast(pl.Datetime("us", "Asia/Ho_Chi_Minh")),
            pl.col("attempt_no").cast(pl.Int32),
            pl.col("driver_load_at_attempt").cast(pl.Int32),
            pl.col("cash_collected_amount").cast(pl.Float64),
        ]
    )

    return result
