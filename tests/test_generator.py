"""Test suite cho generator dữ liệu giao hàng tổng hợp HCMC.

Kiểm tra: tính xác định, số lượng bản ghi, toàn vẹn FK,
phân bố outcome, SLA breach, first-attempt success, event lifecycle, lead time.
"""

from __future__ import annotations

from pathlib import Path

import polars as pl
import pytest

from src.generate.pipeline import run_generation

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"


def _assert_pct_range(series: pl.Series, label: str, lo: float, hi: float) -> None:
    """Kiểm tra tỷ lệ nằm trong khoảng [lo, hi] (%)."""
    pct = series.mean() * 100
    assert lo <= pct <= hi, f"{label}: {pct:.2f}% ngoài khoảng [{lo}%, {hi}%]"


# ===========================================================================
# 1. Tính xác định — chạy generator 2 lần, kết quả phải giống hệt nhau
# ===========================================================================


class TestDeterminism:
    """Chạy generator hai lần với cùng seed, so sánh output."""

    def test_determinism(self, tmp_path: Path) -> None:
        """Chạy run_generation hai lần, so sánh từng bảng parquet."""
        # Chạy lần 1
        outputs1 = run_generation(PROJECT_ROOT)

        # Chạy lần 2
        outputs2 = run_generation(PROJECT_ROOT)

        for name in outputs1:
            df1 = outputs1[name]
            df2 = outputs2[name]
            assert df1.shape == df2.shape, f"{name}: shape khác nhau — {df1.shape} vs {df2.shape}"
            assert df1.equals(df2), f"{name}: nội dung khác nhau giữa 2 lần chạy"


# ===========================================================================
# 2. Số lượng bản ghi (row counts)
# ===========================================================================

# Định nghĩa số dòng kỳ vọng cho từng bảng
EXPECTED_ROW_COUNTS: dict[str, tuple[int, int | None]] = {
    # (exact_count, max_count) — max_count=None nghĩa là kiểm tra chính xác
    "dim_location": (67, None),
    "dim_hub": (12, None),
    "dim_driver": (250, None),
    "dim_seller": (30, None),
    "dim_calendar": (90, None),
    "fct_zone_day_context": (1260, None),  # 90 ngày x 14 zones
    "fct_orders": (100000, None),
    "fct_shipments": (100000, None),
    "fct_tracking_events": (300000, 1200000),  # khoảng
    "fct_delivery_attempts": (100000, 250000),  # khoảng
}


class TestRowCounts:
    """Kiểm tra số lượng bản ghi khớp kỳ vọng."""

    @pytest.mark.parametrize(
        "table_name,expected",
        [
            ("dim_location", 67),
            ("dim_hub", 12),
            ("dim_driver", 250),
            ("dim_seller", 30),
            ("dim_calendar", 90),
            ("fct_zone_day_context", 1260),
            ("fct_orders", 100000),
            ("fct_shipments", 100000),
        ],
        ids=[
            "dim_location",
            "dim_hub",
            "dim_driver",
            "dim_seller",
            "dim_calendar",
            "fct_zone_day_context",
            "fct_orders",
            "fct_shipments",
        ],
    )
    def test_exact_row_count(
        self, raw_data: dict[str, pl.DataFrame], table_name: str, expected: int
    ) -> None:
        """Kiểm tra số dòng chính xác cho dimension và fact tables cố định."""
        actual = raw_data[table_name].height
        assert actual == expected, f"{table_name}: kỳ vọng {expected} dòng, thực tế {actual}"

    def test_tracking_events_row_count(self, raw_data: dict[str, pl.DataFrame]) -> None:
        """fct_tracking_events: 300k-1.2M dòng."""
        actual = raw_data["fct_tracking_events"].height
        assert 300_000 <= actual <= 1_200_000, (
            f"fct_tracking_events: {actual} ngoài khoảng [300000, 1200000]"
        )

    def test_delivery_attempts_row_count(self, raw_data: dict[str, pl.DataFrame]) -> None:
        """fct_delivery_attempts: 100k-250k dòng."""
        actual = raw_data["fct_delivery_attempts"].height
        assert 100_000 <= actual <= 250_000, (
            f"fct_delivery_attempts: {actual} ngoài khoảng [100000, 250000]"
        )


# ===========================================================================
# 3. Toàn vẹn khóa ngoại (FK integrity)
# ===========================================================================


class TestFKIntegrity:
    """Kiểm tra tất cả foreign key đều tồn tại ở bảng tham chiếu."""

    def test_orders_seller_id_in_dim_seller(self, raw_data: dict[str, pl.DataFrame]) -> None:
        """fct_orders.seller_id phải nằm trong dim_seller.seller_id."""
        fk = raw_data["fct_orders"]["seller_id"]
        pk = raw_data["dim_seller"]["seller_id"]
        orphans = fk.filter(~fk.is_in(pk.implode()))
        assert orphans.len() == 0, f"Tìm thấy {orphans.len()} seller_id mồ côi trong fct_orders"

    def test_orders_delivery_location_id_in_dim_location(
        self, raw_data: dict[str, pl.DataFrame]
    ) -> None:
        """fct_orders.delivery_location_id phải nằm trong dim_location.location_id."""
        fk = raw_data["fct_orders"]["delivery_location_id"]
        pk = raw_data["dim_location"]["location_id"]
        orphans = fk.filter(~fk.is_in(pk.implode()))
        assert orphans.len() == 0, (
            f"Tìm thấy {orphans.len()} delivery_location_id mồ côi trong fct_orders"
        )

    def test_shipments_order_id_in_fct_orders(self, raw_data: dict[str, pl.DataFrame]) -> None:
        """fct_shipments.order_id phải nằm trong fct_orders.order_id."""
        fk = raw_data["fct_shipments"]["order_id"]
        pk = raw_data["fct_orders"]["order_id"]
        orphans = fk.filter(~fk.is_in(pk.implode()))
        assert orphans.len() == 0, f"Tìm thấy {orphans.len()} order_id mồ côi trong fct_shipments"

    def test_shipments_delivery_hub_id_in_dim_hub(self, raw_data: dict[str, pl.DataFrame]) -> None:
        """fct_shipments.delivery_hub_id phải nằm trong dim_hub.hub_id."""
        fk = raw_data["fct_shipments"]["delivery_hub_id"]
        pk = raw_data["dim_hub"]["hub_id"]
        orphans = fk.filter(~fk.is_in(pk.implode()))
        assert orphans.len() == 0, (
            f"Tìm thấy {orphans.len()} delivery_hub_id mồ côi trong fct_shipments"
        )

    def test_attempts_shipment_id_in_fct_shipments(self, raw_data: dict[str, pl.DataFrame]) -> None:
        """fct_delivery_attempts.shipment_id phải nằm trong fct_shipments.shipment_id."""
        fk = raw_data["fct_delivery_attempts"]["shipment_id"]
        pk = raw_data["fct_shipments"]["shipment_id"]
        orphans = fk.filter(~fk.is_in(pk.implode()))
        assert orphans.len() == 0, (
            f"Tìm thấy {orphans.len()} shipment_id mồ côi trong fct_delivery_attempts"
        )

    def test_attempts_driver_id_in_dim_driver(self, raw_data: dict[str, pl.DataFrame]) -> None:
        """fct_delivery_attempts.driver_id phải nằm trong dim_driver.driver_id."""
        fk = raw_data["fct_delivery_attempts"]["driver_id"]
        pk = raw_data["dim_driver"]["driver_id"]
        orphans = fk.filter(~fk.is_in(pk.implode()))
        assert orphans.len() == 0, (
            f"Tìm thấy {orphans.len()} driver_id mồ côi trong fct_delivery_attempts"
        )

    def test_events_shipment_id_in_fct_shipments(self, raw_data: dict[str, pl.DataFrame]) -> None:
        """fct_tracking_events.shipment_id phải nằm trong fct_shipments.shipment_id."""
        fk = raw_data["fct_tracking_events"]["shipment_id"]
        pk = raw_data["fct_shipments"]["shipment_id"]
        orphans = fk.filter(~fk.is_in(pk.implode()))
        assert orphans.len() == 0, (
            f"Tìm thấy {orphans.len()} shipment_id mồ côi trong fct_tracking_events"
        )


# ===========================================================================
# 4. Phân bố shipment outcome
# ===========================================================================


class TestShipmentOutcomes:
    """Kiểm tra phân bố final_outcome nằm trong khoảng kỳ vọng."""

    def test_outcome_delivered(self, raw_data: dict[str, pl.DataFrame]) -> None:
        """Tỷ lệ delivered: 85-95%."""
        outcomes = raw_data["fct_shipments"]["final_outcome"]
        delivered = (outcomes == "delivered").cast(pl.Float64)
        _assert_pct_range(delivered, "delivered", 85.0, 95.0)

    def test_outcome_rts(self, raw_data: dict[str, pl.DataFrame]) -> None:
        """Tỷ lệ rts (return-to-seller): 4-10%."""
        outcomes = raw_data["fct_shipments"]["final_outcome"]
        rts = (outcomes == "rts").cast(pl.Float64)
        _assert_pct_range(rts, "rts", 4.0, 10.0)

    def test_outcome_cancelled(self, raw_data: dict[str, pl.DataFrame]) -> None:
        """Tỷ lệ cancelled: 1-5%."""
        outcomes = raw_data["fct_shipments"]["final_outcome"]
        cancelled = (outcomes == "cancelled").cast(pl.Float64)
        _assert_pct_range(cancelled, "cancelled", 1.0, 5.0)


# ===========================================================================
# 5. SLA breach rate
# ===========================================================================


class TestSLABreach:
    """Kiểm tra tỷ lệ vi phạm SLA nằm trong khoảng 8-18%."""

    def test_sla_breach_rate(self, raw_data: dict[str, pl.DataFrame]) -> None:
        """SLA breach rate 8-18% cho các shipment không bị cancelled."""
        ship = raw_data["fct_shipments"]
        non_cancelled = ship.filter(pl.col("final_outcome") != "cancelled")
        breach = non_cancelled["is_sla_breached"].cast(pl.Float64)
        _assert_pct_range(breach, "SLA breach rate", 8.0, 18.0)


# ===========================================================================
# 6. First attempt success rate
# ===========================================================================


class TestFirstAttemptSuccess:
    """Kiểm tra tỷ lệ thành công lần đầu 75-88% cho delivered shipments."""

    def test_first_attempt_success_rate(self, raw_data: dict[str, pl.DataFrame]) -> None:
        """First attempt success rate 75-88% cho shipments đã giao thành công."""
        ship = raw_data["fct_shipments"]
        delivered = ship.filter(pl.col("final_outcome") == "delivered")
        success = delivered["is_first_attempt_success"].cast(pl.Float64)
        _assert_pct_range(success, "First attempt success rate", 75.0, 88.0)


# ===========================================================================
# 7. Event lifecycle — kiểm tra vòng đời sự kiện
# ===========================================================================


class TestEventLifecycle:
    """Kiểm tra mỗi shipment có đủ event theo vòng đời."""

    def _event_sets_by_shipment(
        self, raw_data: dict[str, pl.DataFrame]
    ) -> tuple[set[str], set[str], set[str], set[str]]:
        """Trả về set shipment_id cho từng outcome."""
        events = raw_data["fct_tracking_events"]
        ship = raw_data["fct_shipments"]

        # Shipment ID theo outcome
        delivered_ids = set(
            ship.filter(pl.col("final_outcome") == "delivered")["shipment_id"].to_list()
        )
        rts_ids = set(ship.filter(pl.col("final_outcome") == "rts")["shipment_id"].to_list())
        cancelled_ids = set(
            ship.filter(pl.col("final_outcome") == "cancelled")["shipment_id"].to_list()
        )

        # Mapping shipment_id -> set(event_code)
        event_map: dict[str, set[str]] = {}
        for row in events.iter_rows(named=True):
            sid = row["shipment_id"]
            code = row["event_code"]
            event_map.setdefault(sid, set()).add(code)

        return delivered_ids, rts_ids, cancelled_ids, event_map

    def test_every_shipment_has_order_created(self, raw_data: dict[str, pl.DataFrame]) -> None:
        """Mỗi shipment phải có ít nhất event ORDER_CREATED."""
        events = raw_data["fct_tracking_events"]
        created_shipments = set(
            events.filter(pl.col("event_code") == "ORDER_CREATED")["shipment_id"].to_list()
        )
        all_shipments = set(raw_data["fct_shipments"]["shipment_id"].to_list())
        missing = all_shipments - created_shipments
        assert len(missing) == 0, f"{len(missing)} shipment thiếu event ORDER_CREATED"

    def test_delivered_shipments_have_delivered_event(
        self, raw_data: dict[str, pl.DataFrame]
    ) -> None:
        """Shipment đã giao thành công phải có event DELIVERED."""
        events = raw_data["fct_tracking_events"]
        ship = raw_data["fct_shipments"]

        delivered_ids = set(
            ship.filter(pl.col("final_outcome") == "delivered")["shipment_id"].to_list()
        )
        event_delivered_ids = set(
            events.filter(pl.col("event_code") == "DELIVERED")["shipment_id"].to_list()
        )
        missing = delivered_ids - event_delivered_ids
        assert len(missing) == 0, f"{len(missing)} delivered shipment thiếu event DELIVERED"

    def test_rts_shipments_have_return_initiated(self, raw_data: dict[str, pl.DataFrame]) -> None:
        """Shipment RTS phải có event RETURN_INITIATED."""
        events = raw_data["fct_tracking_events"]
        ship = raw_data["fct_shipments"]

        rts_ids = set(ship.filter(pl.col("final_outcome") == "rts")["shipment_id"].to_list())
        event_return_ids = set(
            events.filter(pl.col("event_code") == "RETURN_INITIATED")["shipment_id"].to_list()
        )
        missing = rts_ids - event_return_ids
        assert len(missing) == 0, f"{len(missing)} RTS shipment thiếu event RETURN_INITIATED"

    def test_cancelled_shipments_have_cancellation_event(
        self, raw_data: dict[str, pl.DataFrame]
    ) -> None:
        """Shipment cancelled phải có ít nhất 1 event thuộc nhóm cancellation."""
        events = raw_data["fct_tracking_events"]
        ship = raw_data["fct_shipments"]

        cancelled_ids = set(
            ship.filter(pl.col("final_outcome") == "cancelled")["shipment_id"].to_list()
        )

        # Các event code thuộc nhóm cancellation
        cancel_event_codes = {
            "CANCELLED_BY_CUSTOMER",
            "CANCELLED_BY_SELLER",
            "CANCELLED_IN_TRANSIT",
        }
        event_cancel_ids = set(
            events.filter(pl.col("event_code").is_in(cancel_event_codes))["shipment_id"].to_list()
        )
        missing = cancelled_ids - event_cancel_ids
        assert len(missing) == 0, f"{len(missing)} cancelled shipment thiếu event cancellation"


# ===========================================================================
# 8. Lead time không âm
# ===========================================================================


class TestLeadTime:
    """Kiểm tra lead_time_hours dương cho các shipment không bị cancelled."""

    def test_no_negative_lead_time(self, raw_data: dict[str, pl.DataFrame]) -> None:
        """lead_time_hours phải > 0 cho tất cả shipment không cancelled."""
        ship = raw_data["fct_shipments"]
        non_cancelled = ship.filter(
            (pl.col("final_outcome") != "cancelled") & pl.col("lead_time_hours").is_not_null()
        )
        negative = non_cancelled.filter(pl.col("lead_time_hours") <= 0)
        assert negative.height == 0, f"Tìm thấy {negative.height} shipment có lead_time_hours <= 0"
