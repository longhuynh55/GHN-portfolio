from __future__ import annotations

import random
from bisect import bisect_left
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path  # noqa: TC003 — Path dung o runtime
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import polars as pl

from .attempts import build_delivery_attempts
from .config import get_project_paths, load_yaml
from .dirty_data import inject_dirty_data
from .events import build_tracking_events

try:
    LOCAL_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
except ZoneInfoNotFoundError:
    # Fallback khi runtime khong co tzdata (pho bien tren Windows sandbox).
    LOCAL_TZ = timezone(timedelta(hours=7), name="Asia/Ho_Chi_Minh")


@dataclass(frozen=True)
class ZoneMeta:
    zone_name: str
    zone_type: str
    traffic_zone: str
    default_sla_tier: str
    order_share_hint: float
    distance_to_center_km: float
    rain_risk_multiplier: float
    zone_traffic_multiplier: float


class WeightedSampler:
    def __init__(self, items: list[Any], weights: list[float]) -> None:
        if not items or len(items) != len(weights):
            raise ValueError("Items and weights must be non-empty and aligned.")
        total = 0.0
        self.items = items
        self.cumulative: list[float] = []
        for weight in weights:
            total += max(weight, 0.0)
            self.cumulative.append(total)
        if total <= 0:
            raise ValueError("Total weight must be positive.")
        self.total = total

    def sample(self, rng: random.Random) -> Any:
        target = rng.random() * self.total
        index = bisect_left(self.cumulative, target)
        return self.items[index]


def _round_money(value: float) -> float:
    return round(value, 2)


def _bounded(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


def _make_id(prefix: str, index: int, width: int) -> str:
    return f"{prefix}-{index:0{width}d}"


def _load_zone_meta(root: Path) -> dict[str, ZoneMeta]:
    raw = load_yaml(get_project_paths(root).operational_zones_config)
    meta: dict[str, ZoneMeta] = {}
    for item in raw.get("operational_zones", []):
        zone = ZoneMeta(
            zone_name=item["zone_name"],
            zone_type=item["zone_type"],
            traffic_zone=item["traffic_zone"],
            default_sla_tier=item["default_sla_tier"],
            order_share_hint=float(item["order_share_hint"]),
            distance_to_center_km=float(item["distance_to_center_km"]),
            rain_risk_multiplier=float(item["rain_risk_multiplier"]),
            zone_traffic_multiplier=float(item["zone_traffic_multiplier"]),
        )
        meta[zone.zone_name] = zone
    return meta


def build_dim_location(zone_meta: dict[str, ZoneMeta], wards_df: pl.DataFrame) -> pl.DataFrame:
    rows: list[dict[str, Any]] = []
    for idx, record in enumerate(wards_df.iter_rows(named=True), start=1):
        zone = zone_meta[record["operational_zone"]]
        rows.append(
            {
                "location_id": _make_id("LOC", idx, 4),
                "city_name": "Ho Chi Minh City",
                "operational_zone": zone.zone_name,
                "ward_code": str(record["ward_code"]),
                "ward_name": record["ward_name"],
                "zone_type": zone.zone_type,
                "traffic_zone": zone.traffic_zone,
                "distance_to_center_km": zone.distance_to_center_km,
                "default_sla_tier": zone.default_sla_tier,
            }
        )
    return pl.from_dicts(rows, infer_schema_length=len(rows))


def build_dim_hub(routing_config: dict[str, Any], dim_location: pl.DataFrame) -> pl.DataFrame:
    primary_location = {
        row["operational_zone"]: row["location_id"]
        for row in (
            dim_location.group_by("operational_zone")
            .agg(pl.col("location_id").sort().first().alias("location_id"))
            .to_dicts()
        )
    }
    zones_by_hub = routing_config["zones_served_by_delivery_hub"]
    sort_hub_ids = sorted(set(routing_config["sort_hub_by_delivery_hub"].values()))
    delivery_hub_ids = sorted(zones_by_hub.keys())

    rows: list[dict[str, Any]] = []
    for index, hub_id in enumerate(sort_hub_ids, start=1):
        anchor_zone = zones_by_hub[delivery_hub_ids[min(index - 1, len(delivery_hub_ids) - 1)]][0]
        rows.append(
            {
                "hub_id": hub_id,
                "hub_name": f"Sort Hub {index}",
                "hub_type": "sort_center",
                "operational_zone": anchor_zone,
                "location_id": primary_location[anchor_zone],
                "daily_capacity_orders": 800,
                "max_driver_load": 0,
                "operating_start_hour": 0,
                "operating_end_hour": 23,
                "is_active": True,
            }
        )
    for index, hub_id in enumerate(delivery_hub_ids, start=1):
        served_zones = zones_by_hub[hub_id]
        base_capacity = 160 + (len(served_zones) * 80)
        rows.append(
            {
                "hub_id": hub_id,
                "hub_name": f"Delivery Hub {index}",
                "hub_type": "delivery_station",
                "operational_zone": served_zones[0],
                "location_id": primary_location[served_zones[0]],
                "daily_capacity_orders": base_capacity,
                "max_driver_load": 28,
                "operating_start_hour": 6,
                "operating_end_hour": 22,
                "is_active": True,
            }
        )
    return pl.from_dicts(rows, infer_schema_length=len(rows))


def build_dim_driver(dim_hub: pl.DataFrame, driver_count: int, seed: int) -> pl.DataFrame:
    rng = random.Random(seed + 17)
    delivery_hubs = [row for row in dim_hub.to_dicts() if row["hub_type"] == "delivery_station"]
    per_hub: dict[str, int] = {}
    remaining = driver_count
    for index, hub in enumerate(delivery_hubs, start=1):
        if index == len(delivery_hubs):
            per_hub[hub["hub_id"]] = remaining
        else:
            allocation = min(35, max(15, remaining // max(1, len(delivery_hubs) - index + 1)))
            per_hub[hub["hub_id"]] = allocation
            remaining -= allocation

    rows: list[dict[str, Any]] = []
    counter = 1
    for hub in delivery_hubs:
        for _ in range(per_hub[hub["hub_id"]]):
            tier_roll = rng.random()
            experience = "junior" if tier_roll < 0.25 else ("mid" if tier_roll < 0.75 else "senior")
            rows.append(
                {
                    "driver_id": _make_id("DRV", counter, 4),
                    "driver_name": f"Driver {counter}",
                    "home_hub_id": hub["hub_id"],
                    "shift_type": rng.choice(["morning", "full_day", "swing"]),
                    "vehicle_type": "motorbike" if rng.random() < 0.93 else "van",
                    "experience_tier": experience,
                    "active_from_date": date(2025, 12, 1),
                    "is_active": True,
                }
            )
            counter += 1
    return pl.DataFrame(rows)


def build_dim_calendar(dataset_config: dict[str, Any], seed: int) -> pl.DataFrame:
    rng = random.Random(seed + 23)
    start_date = datetime.strptime(dataset_config["date_range"]["start_date"], "%Y-%m-%d").date()
    num_days = int(dataset_config["date_range"]["num_days"])
    sale_days = set(rng.sample(range(num_days), k=5))
    flash_day = (
        rng.choice(list(set(range(num_days)) - sale_days))
        if num_days > 5
        else rng.randrange(num_days)
    )

    rows: list[dict[str, Any]] = []
    for offset in range(num_days):
        current_date = start_date + timedelta(days=offset)
        weekday = current_date.isoweekday()
        is_weekend = weekday >= 6

        rain_roll = rng.random()
        if rain_roll < 0.40:
            rain = "none"
        elif rain_roll < 0.70:
            rain = "light"
        elif rain_roll < 0.90:
            rain = "moderate"
        else:
            rain = "heavy"

        traffic_base = 1.0 + (0.14 if not is_weekend else -0.05)
        if rain == "heavy":
            traffic_base += rng.uniform(0.15, 0.30)
        elif rain == "moderate":
            traffic_base += rng.uniform(0.05, 0.12)

        volume_multiplier = 1.0
        if is_weekend:
            volume_multiplier += rng.uniform(0.05, 0.12)
        if offset in sale_days or offset == flash_day:
            volume_multiplier += rng.uniform(0.15, 0.45)

        rows.append(
            {
                "date_key": current_date,
                "day_of_week": weekday,
                "is_weekend": is_weekend,
                "is_holiday_proxy": False,
                "is_sale_day": offset in sale_days or offset == flash_day,
                "campaign_name": "flash_sale"
                if offset == flash_day
                else (
                    "mid_month_sale"
                    if offset in sale_days and 14 <= current_date.day <= 16
                    else (
                        "payday"
                        if offset in sale_days and 25 <= current_date.day <= 28
                        else ("sale" if offset in sale_days else None)
                    )
                ),
                "rain_intensity": rain,
                "traffic_index_city": round(traffic_base, 3),
                "volume_multiplier": round(volume_multiplier, 3),
            }
        )
    return pl.from_dicts(rows, infer_schema_length=len(rows))


def _escalate_rain(rain: str) -> str:
    order = ["none", "light", "moderate", "heavy"]
    index = order.index(rain)
    return order[min(index + 1, len(order) - 1)]


def build_zone_day_context(
    dim_calendar: pl.DataFrame, zone_meta: dict[str, ZoneMeta], seed: int
) -> pl.DataFrame:
    rng = random.Random(seed + 31)
    rows: list[dict[str, Any]] = []
    for calendar_row in dim_calendar.to_dicts():
        for zone in zone_meta.values():
            local_rain = calendar_row["rain_intensity"]
            if zone.rain_risk_multiplier >= 1.3 and rng.random() < min(
                0.45, (zone.rain_risk_multiplier - 1.0) * 0.35
            ):
                local_rain = _escalate_rain(local_rain)

            traffic_index = calendar_row["traffic_index_city"] * zone.zone_traffic_multiplier
            if calendar_row["is_weekend"]:
                traffic_index *= 0.95
            if local_rain == "heavy":
                traffic_index *= 1.06
            elif local_rain == "moderate":
                traffic_index *= 1.03

            hub_stress = 1.0 + ((calendar_row["volume_multiplier"] - 1.0) * 0.65)
            if zone.order_share_hint >= 0.10:
                hub_stress += 0.05
            if local_rain == "heavy":
                hub_stress += 0.08
            elif local_rain == "moderate":
                hub_stress += 0.04

            last_mile_risk = 1.0 + max(0.0, traffic_index - 1.0) * 0.35
            if local_rain == "heavy":
                last_mile_risk += 0.12
            elif local_rain == "moderate":
                last_mile_risk += 0.06

            zone_volume_multiplier = 1.0 + rng.uniform(-0.06, 0.08)
            if zone.zone_type == "urban":
                zone_volume_multiplier += 0.03

            rows.append(
                {
                    "date_key": calendar_row["date_key"],
                    "operational_zone": zone.zone_name,
                    "rain_intensity_local": local_rain,
                    "traffic_index_zone": round(traffic_index, 3),
                    "hub_stress_multiplier": round(hub_stress, 3),
                    "last_mile_risk_multiplier": round(last_mile_risk, 3),
                    "zone_volume_multiplier": round(zone_volume_multiplier, 3),
                }
            )
    return pl.from_dicts(rows, infer_schema_length=len(rows))


def build_dim_seller(
    seller_count: int, dim_location: pl.DataFrame, zone_meta: dict[str, ZoneMeta], seed: int
) -> pl.DataFrame:
    rng = random.Random(seed + 43)
    segment_sampler = WeightedSampler(
        ["fashion", "beauty", "electronics", "grocery", "marketplace"],
        [0.25, 0.20, 0.15, 0.10, 0.30],
    )
    pickup_candidates = defaultdict(list)
    for record in dim_location.to_dicts():
        pickup_candidates[record["operational_zone"]].append(record)
    zone_sampler = WeightedSampler(
        list(zone_meta.keys()),
        [zone.order_share_hint for zone in zone_meta.values()],
    )
    cod_by_segment = {
        "fashion": (0.72, 0.84),
        "beauty": (0.70, 0.82),
        "electronics": (0.55, 0.70),
        "grocery": (0.42, 0.56),
        "marketplace": (0.70, 0.86),
    }

    rows: list[dict[str, Any]] = []
    for index in range(1, seller_count + 1):
        segment = segment_sampler.sample(rng)
        pickup_zone = zone_sampler.sample(rng)
        pickup_location = rng.choice(pickup_candidates[pickup_zone])
        lower, upper = cod_by_segment[segment]
        rows.append(
            {
                "seller_id": _make_id("SEL", index, 4),
                "seller_name": f"Seller {index}",
                "seller_segment": segment,
                "pickup_location_id": pickup_location["location_id"],
                "pickup_zone": pickup_zone,
                "avg_daily_orders": rng.randint(25, 180),
                "cod_share": round(rng.uniform(lower, upper), 3),
                "fragile_share": round(rng.uniform(0.05, 0.28), 3),
                "address_quality_baseline": round(rng.uniform(0.76, 0.95), 3),
            }
        )
    return pl.from_dicts(rows, infer_schema_length=len(rows))


def _service_type_for_zone(zone_type: str, rng: random.Random) -> str:
    roll = rng.random()
    if zone_type == "urban":
        return "same_day" if roll < 0.16 else ("next_day" if roll < 0.78 else "standard")
    if zone_type == "inner_suburban":
        return "same_day" if roll < 0.06 else ("next_day" if roll < 0.62 else "standard")
    return "same_day" if roll < 0.03 else ("next_day" if roll < 0.45 else "standard")


def _parcel_size(rng: random.Random) -> str:
    roll = rng.random()
    return "S" if roll < 0.50 else ("M" if roll < 0.85 else "L")


def _weight_for_parcel(size: str, rng: random.Random) -> int:
    if size == "S":
        return rng.randint(100, 800)
    if size == "M":
        return rng.randint(801, 2500)
    return rng.randint(2501, 8000)


def _timestamp_on_date(base_date: date, rng: random.Random) -> datetime:
    sampler = WeightedSampler([10, 11, 12, 20, 21, 22], [0.20, 0.18, 0.12, 0.24, 0.16, 0.10])
    return datetime.combine(
        base_date,
        time(hour=sampler.sample(rng), minute=rng.randint(0, 59), second=rng.randint(0, 59)),
        tzinfo=LOCAL_TZ,
    )


def _customer_window(address_type: str, rng: random.Random) -> str:
    if address_type == "office":
        weights = [0.05, 0.25, 0.35, 0.35]
    elif address_type == "boarding_house":
        weights = [0.10, 0.20, 0.30, 0.40]
    else:
        weights = [0.15, 0.25, 0.20, 0.40]
    return WeightedSampler(["morning", "afternoon", "evening", "flexible"], weights).sample(rng)


def build_orders(
    dataset_config: dict[str, Any],
    zone_day_context: pl.DataFrame,
    dim_location: pl.DataFrame,
    dim_seller: pl.DataFrame,
    zone_meta: dict[str, ZoneMeta],
    seed: int,
) -> pl.DataFrame:
    rng = random.Random(seed + 59)
    total_orders = int(dataset_config["scale"]["orders"])
    context_rows = zone_day_context.to_dicts()
    context_lookup = {(row["date_key"], row["operational_zone"]): row for row in context_rows}
    cell_sampler = WeightedSampler(
        [(row["date_key"], row["operational_zone"]) for row in context_rows],
        [
            zone_meta[row["operational_zone"]].order_share_hint * row["zone_volume_multiplier"]
            for row in context_rows
        ],
    )

    wards_by_zone = defaultdict(list)
    for location in dim_location.to_dicts():
        wards_by_zone[location["operational_zone"]].append(location)

    sellers = dim_seller.to_dicts()
    seller_by_id = {seller["seller_id"]: seller for seller in sellers}
    seller_sampler = WeightedSampler(
        [seller["seller_id"] for seller in sellers],
        [seller["avg_daily_orders"] for seller in sellers],
    )

    rows: list[dict[str, Any]] = []
    for index in range(1, total_orders + 1):
        order_date, zone_name = cell_sampler.sample(rng)
        zone = zone_meta[zone_name]
        seller = seller_by_id[seller_sampler.sample(rng)]
        location = rng.choice(wards_by_zone[zone_name])
        created_at = _timestamp_on_date(order_date, rng)
        service_type = _service_type_for_zone(zone.zone_type, rng)
        payment_type = "COD" if rng.random() < seller["cod_share"] else "prepaid"
        parcel_size = _parcel_size(rng)
        address_type = rng.choice(
            {
                "urban": ["apartment", "office", "shop_house", "townhouse"],
                "inner_suburban": ["apartment", "townhouse", "shop_house", "boarding_house"],
                "outer_suburban": ["townhouse", "boarding_house", "shop_house"],
            }[zone.zone_type]
        )
        hem_score = rng.choices([0, 1, 2, 3, 4, 5], weights=[15, 20, 24, 21, 12, 8], k=1)[0]
        quality = (
            seller["address_quality_baseline"]
            - (hem_score * 0.03)
            - (0.05 if address_type == "boarding_house" else 0.0)
            + rng.uniform(-0.03, 0.03)
        )
        declared_value = float(rng.randint(70_000, 2_500_000))
        rows.append(
            {
                "order_id": _make_id("ORD", index, 7),
                "seller_id": seller["seller_id"],
                "_seller_pickup_zone": seller["pickup_zone"],
                "order_created_at": created_at,
                "promised_delivery_date": order_date
                + timedelta(days={"same_day": 0, "next_day": 1, "standard": 2}[service_type]),
                "service_type": service_type,
                "payment_type": payment_type,
                "cod_amount": _round_money(declared_value * rng.uniform(0.55, 1.0))
                if payment_type == "COD"
                else None,
                "declared_value": _round_money(declared_value),
                "weight_gram": _weight_for_parcel(parcel_size, rng),
                "parcel_size": parcel_size,
                "is_fragile": rng.random() < seller["fragile_share"],
                "delivery_location_id": location["location_id"],
                "delivery_zone": zone_name,
                "address_type": address_type,
                "address_quality_score": round(_bounded(quality, 0.55, 0.98), 3),
                "hem_score": hem_score,
                "building_restriction_flag": address_type in {"apartment", "office"}
                and rng.random() < 0.55,
                "customer_available_window": _customer_window(address_type, rng),
                "order_date": order_date,
                "_context_rain": context_lookup[(order_date, zone_name)]["rain_intensity_local"],
                "_context_hub_stress": context_lookup[(order_date, zone_name)][
                    "hub_stress_multiplier"
                ],
            }
        )
    return pl.from_dicts(rows, infer_schema_length=len(rows)).with_columns(
        pl.col("order_created_at").cast(pl.Datetime("us", "Asia/Ho_Chi_Minh"))
    )


def build_shipments(
    orders_df: pl.DataFrame,
    routing_config: dict[str, Any],
    dim_driver: pl.DataFrame,
    zone_meta: dict[str, ZoneMeta],
    seed: int,
) -> pl.DataFrame:
    rng = random.Random(seed + 71)
    drivers_by_hub = defaultdict(list)
    same_hub_skip_sort = bool(routing_config.get("same_hub_skip_sort", True))
    for driver in dim_driver.to_dicts():
        drivers_by_hub[driver["home_hub_id"]].append(driver["driver_id"])

    rows: list[dict[str, Any]] = []
    for index, order in enumerate(orders_df.to_dicts(), start=1):
        zone = zone_meta[order["delivery_zone"]]
        delivery_hub_id = routing_config["delivery_hub_by_delivery_zone"][order["delivery_zone"]]
        pickup_hub_id = routing_config["pickup_hub_by_seller_zone"].get(
            order["_seller_pickup_zone"], delivery_hub_id
        )
        skip_sort = same_hub_skip_sort and pickup_hub_id == delivery_hub_id

        if order["service_type"] == "same_day":
            sla_commit_hours = rng.randint(8, 14)
        elif order["service_type"] == "next_day":
            sla_commit_hours = rng.randint(22, 36)
        else:
            sla_commit_hours = rng.randint(34, 62)
        if zone.zone_type == "outer_suburban":
            sla_commit_hours += rng.randint(4, 10)

        risk = 0.08 + (0.02 if order["payment_type"] == "COD" else 0.0)
        if order["address_quality_score"] < 0.75:
            risk += 0.05
        if order["_context_rain"] == "heavy":
            risk += 0.03
        elif order["_context_rain"] == "moderate":
            risk += 0.015
        if order["_context_hub_stress"] > 1.05:
            risk += 0.03
        if zone.zone_type == "outer_suburban":
            risk += 0.02

        cancel_risk = _bounded(
            0.02 + (0.01 if order["address_quality_score"] < 0.70 else 0.0), 0.01, 0.05
        )
        rts_risk = _bounded(0.02 + risk * 0.35, 0.04, 0.08)
        delivered_risk = _bounded(1.0 - cancel_risk - rts_risk, 0.68, 0.94)
        outcome = WeightedSampler(
            ["delivered", "rts", "cancelled"], [delivered_risk, rts_risk, cancel_risk]
        ).sample(rng)

        created_at = order["order_created_at"]
        service = order["service_type"]
        # Khoang thoi gian phu hop voi loai dich vu
        if service == "same_day":
            pickup_range = (0.3, 1.5)
            sort_range = (0.3, 1.0)
            hub_range = (0.5, 2.0)
            ofd_range = (0.3, 1.0)
        elif service == "next_day":
            pickup_range = (0.5, 3.0)
            sort_range = (0.5, 3.0)
            hub_range = (1.0, 5.0)
            ofd_range = (0.5, 2.0)
        else:
            pickup_range = (1.0, 5.0)
            sort_range = (1.0, 5.0)
            hub_range = (2.0, 8.0)
            ofd_range = (1.0, 3.0)

        pickup_time = created_at + timedelta(hours=rng.uniform(*pickup_range))
        first_hub_in_time = (
            None if skip_sort else pickup_time + timedelta(hours=rng.uniform(*sort_range))
        )
        if skip_sort:
            delivery_hub_in_time = pickup_time + timedelta(hours=rng.uniform(0.2, 1.0))
        else:
            assert first_hub_in_time is not None  # Luon non-None khi skip_sort=False
            delivery_hub_in_time = first_hub_in_time + timedelta(hours=rng.uniform(*hub_range))
        first_out_for_delivery_time = delivery_hub_in_time + timedelta(
            hours=rng.uniform(*ofd_range)
        )

        delivered_time = None
        returned_time = None
        cancelled_time = None
        cancellation_stage = None
        cancellation_reason_code = None
        attempt_count = 0
        shipment_status = "created"

        if outcome == "cancelled":
            stage_roll = rng.random()
            if stage_roll < 0.65:
                cancellation_stage = "pre_pickup"
                cancelled_time = created_at + timedelta(hours=rng.uniform(0.2, 3.5))
                pickup_time = None
                first_hub_in_time = None
                delivery_hub_in_time = None
                first_out_for_delivery_time = None
            elif stage_roll < 0.85:
                cancellation_stage = "post_pickup"
                cancelled_time = pickup_time + timedelta(hours=rng.uniform(0.5, 5.0))
                first_hub_in_time = None
                delivery_hub_in_time = None
                first_out_for_delivery_time = None
            else:
                cancellation_stage = "in_transit"
                if skip_sort:
                    assert delivery_hub_in_time is not None
                    cancelled_time = delivery_hub_in_time + timedelta(hours=rng.uniform(0.5, 8.0))
                else:
                    assert first_hub_in_time is not None
                    cancelled_time = first_hub_in_time + timedelta(hours=rng.uniform(0.5, 8.0))
                if rng.random() < 0.45:
                    delivery_hub_in_time = None
                first_out_for_delivery_time = None
            cancellation_reason_code = rng.choice(
                [
                    "customer_cancelled",
                    "seller_unavailable",
                    "ops_cancellation",
                    "damaged_before_dispatch",
                ]
            )
            shipment_status = "cancelled"
        elif outcome == "rts":
            attempt_count = rng.choice([2, 2, 3])
            returned_time = first_out_for_delivery_time + timedelta(
                days=attempt_count - 1, hours=rng.uniform(10.0, 28.0)
            )
            shipment_status = "returned_to_seller"
        else:
            attempt_count = rng.choices([1, 2, 3], weights=[0.82, 0.14, 0.04], k=1)[0]
            delivery_gap = (0.5, 3.0) if service == "same_day" else (1.0, 6.0)
            delivered_time = first_out_for_delivery_time + timedelta(
                days=attempt_count - 1, hours=rng.uniform(*delivery_gap)
            )
            shipment_status = "delivered"

        outcome_time = delivered_time or returned_time or cancelled_time
        rows.append(
            {
                "shipment_id": _make_id("SHP", index, 7),
                "order_id": order["order_id"],
                "pickup_hub_id": pickup_hub_id,
                "delivery_hub_id": delivery_hub_id,
                "assigned_driver_id": rng.choice(drivers_by_hub[delivery_hub_id])
                if drivers_by_hub[delivery_hub_id]
                else None,
                "shipment_status": shipment_status,
                "final_outcome": outcome,
                "sla_commit_hours": sla_commit_hours,
                "pickup_time": pickup_time,
                "first_hub_in_time": first_hub_in_time,
                "delivery_hub_in_time": delivery_hub_in_time,
                "first_out_for_delivery_time": first_out_for_delivery_time,
                "delivered_time": delivered_time,
                "returned_time": returned_time,
                "cancelled_time": cancelled_time,
                "cancellation_stage": cancellation_stage,
                "cancellation_reason_code": cancellation_reason_code,
                "attempt_count": attempt_count,
                "is_first_attempt_success": outcome == "delivered" and attempt_count == 1,
                "is_sla_breached": outcome != "cancelled"
                and outcome_time > created_at + timedelta(hours=sla_commit_hours),
                "lead_time_hours": round((outcome_time - created_at).total_seconds() / 3600.0, 2),
                "hub_load_ratio_at_dispatch": round(
                    order["_context_hub_stress"] + rng.uniform(-0.05, 0.08), 3
                ),
                "rain_intensity_at_last_mile": order["_context_rain"],
                "shipment_date": order["order_date"],
            }
        )
    return pl.from_dicts(rows, infer_schema_length=len(rows)).with_columns(
        [
            pl.col("pickup_time").cast(pl.Datetime("us", "Asia/Ho_Chi_Minh")),
            pl.col("first_hub_in_time").cast(pl.Datetime("us", "Asia/Ho_Chi_Minh")),
            pl.col("delivery_hub_in_time").cast(pl.Datetime("us", "Asia/Ho_Chi_Minh")),
            pl.col("first_out_for_delivery_time").cast(pl.Datetime("us", "Asia/Ho_Chi_Minh")),
            pl.col("delivered_time").cast(pl.Datetime("us", "Asia/Ho_Chi_Minh")),
            pl.col("returned_time").cast(pl.Datetime("us", "Asia/Ho_Chi_Minh")),
            pl.col("cancelled_time").cast(pl.Datetime("us", "Asia/Ho_Chi_Minh")),
        ]
    )


def _drop_internal_columns(df: pl.DataFrame) -> pl.DataFrame:
    internal = [column for column in df.columns if column.startswith("_")]
    return df.drop(internal) if internal else df


def _write_frame(frame: pl.DataFrame, output_dir: Path, name: str) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    frame.write_parquet(output_dir / f"{name}.parquet")


def run_generation(root: Path) -> dict[str, pl.DataFrame]:
    paths = get_project_paths(root)
    dataset_config = load_yaml(paths.dataset_config)
    zone_meta = _load_zone_meta(root)
    routing_config = load_yaml(paths.hub_routing_config)
    wards_df = pl.read_csv(paths.wards_reference)
    seed = int(dataset_config["seed"])

    dim_location = build_dim_location(zone_meta, wards_df)
    dim_hub = build_dim_hub(routing_config, dim_location)
    dim_driver = build_dim_driver(dim_hub, int(dataset_config["scale"]["drivers"]), seed)
    dim_calendar = build_dim_calendar(dataset_config, seed)
    zone_day_context = build_zone_day_context(dim_calendar, zone_meta, seed)
    dim_seller = build_dim_seller(
        int(dataset_config["scale"]["sellers"]), dim_location, zone_meta, seed
    )
    orders = build_orders(
        dataset_config, zone_day_context, dim_location, dim_seller, zone_meta, seed
    )
    shipments = build_shipments(orders, routing_config, dim_driver, zone_meta, seed)

    # Phase 2.5: delivery attempts, tracking events, dirty data
    raw_dir = root / dataset_config["outputs"]["raw_dir"]
    orders_clean = _drop_internal_columns(orders)

    attempts = build_delivery_attempts(shipments, orders, seed)
    events = build_tracking_events(shipments, orders_clean, attempts, root=root, seed=seed)

    if dataset_config.get("features", {}).get("enable_dirty_data", True):
        events = inject_dirty_data(events, shipments, seed, dataset_config)

    outputs = {
        "dim_location": dim_location,
        "dim_hub": dim_hub,
        "dim_driver": dim_driver,
        "dim_seller": dim_seller,
        "dim_calendar": dim_calendar,
        "fct_zone_day_context": zone_day_context,
        "fct_orders": orders_clean,
        "fct_shipments": shipments,
        "fct_tracking_events": events,
        "fct_delivery_attempts": attempts,
    }
    for name, frame in outputs.items():
        _write_frame(frame, raw_dir, name)
    return outputs
