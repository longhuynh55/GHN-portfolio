"""Cấu hình pytest cho test suite pipeline dữ liệu giao hàng HCMC."""

from __future__ import annotations

from pathlib import Path

import polars as pl
import pytest

# Thư mục gốc của project
PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"


@pytest.fixture(scope="session")
def raw_data() -> dict[str, pl.DataFrame]:
    """Đọc tất cả file parquet trong data/raw/ một lần duy nhất cho toàn bộ session.

    Returns:
        dict mapping tên bảng -> DataFrame, ví dụ {"dim_location": DataFrame(...), ...}
    """
    tables = [
        "dim_location",
        "dim_hub",
        "dim_driver",
        "dim_seller",
        "dim_calendar",
        "fct_zone_day_context",
        "fct_orders",
        "fct_shipments",
        "fct_tracking_events",
        "fct_delivery_attempts",
    ]
    data: dict[str, pl.DataFrame] = {}
    for name in tables:
        path = RAW_DIR / f"{name}.parquet"
        assert path.exists(), f"Thiếu file dữ liệu raw: {path}"
        data[name] = pl.read_parquet(path)
    return data
