"""Export mart data sang CSV cho Looker Studio.

Chay: python -m scripts.export_to_csv --root .
Output: dashboard/export_csv/*.csv
"""

from __future__ import annotations

import argparse
from pathlib import Path

import duckdb

from src.sql_runner import _register_views, _run_sql_files


def _export_query(con: duckdb.DuckDBPyConnection, query: str, csv_path: Path) -> int:
    """Export ket qua query sang CSV, tra ve so dong."""
    con.execute(f"COPY ({query}) TO '{csv_path.as_posix()}' (HEADER, DELIMITER ',')")
    count = con.execute(f"SELECT COUNT(*) FROM ({query})").fetchone()[0]
    return count


def export(root: Path) -> None:
    processed_dir = root / "data" / "processed"
    sql_dir = root / "sql"
    export_dir = root / "dashboard" / "export_csv"
    export_dir.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(":memory:")

    # Register processed parquet as views
    views = _register_views(con, processed_dir)
    print(f"Registered {len(views)} views: {', '.join(views)}")

    # Run staging
    print("\nRunning staging SQL...")
    staging_results = _run_sql_files(con, sql_dir / "staging", "staging")
    if not all(r["status"] == "OK" for r in staging_results):
        print("ERROR: Staging failed")
        return

    # Run marts
    print("\nRunning marts SQL...")
    marts_results = _run_sql_files(con, sql_dir / "marts", "marts")
    if not all(r["status"] == "OK" for r in marts_results):
        print("ERROR: Marts failed")
        return

    # Export mart tables to CSV
    mart_tables = [r["table"] for r in marts_results if r.get("table")]
    print(f"\nExporting {len(mart_tables)} mart tables...")

    for table_name in mart_tables:
        csv_path = export_dir / f"{table_name}.csv"
        count = _export_query(con, f"SELECT * FROM {table_name}", csv_path)
        print(f"  {table_name}: {count} rows -> {csv_path.name}")

    # Export dashboard-ready aggregated views
    print("\nExporting dashboard summary views...")

    # 1. KPI Summary
    kpi_query = """
        SELECT
            'On-Time Delivery Rate' AS metric,
            ROUND(AVG(on_time_delivery_rate) * 100, 1) AS value_pct,
            '82-92%' AS target
        FROM mart_dashboard_overview_daily
        UNION ALL
        SELECT 'SLA Breach Rate', ROUND(AVG(sla_breach_rate) * 100, 1), '8-18%' FROM mart_dashboard_overview_daily
        UNION ALL
        SELECT 'First Attempt Success', ROUND(AVG(first_attempt_success_rate) * 100, 1), '75-88%' FROM mart_dashboard_zone_daily
        UNION ALL
        SELECT 'RTS Rate', ROUND(AVG(rts_rate) * 100, 1), '4-8%' FROM mart_dashboard_overview_daily
        UNION ALL
        SELECT 'Retry Rate', ROUND(AVG(retry_rate) * 100, 1), '10-22%' FROM mart_dashboard_overview_daily
    """
    count = _export_query(con, kpi_query, export_dir / "kpi_summary.csv")
    print(f"  kpi_summary: {count} rows")

    # 2. Daily trend
    daily_query = """
        SELECT
            date_key,
            shipments_completed AS total_shipments,
            ROUND(on_time_delivery_rate * 100, 1) AS on_time_rate_pct,
            ROUND(sla_breach_rate * 100, 1) AS sla_breach_pct,
            ROUND(avg_lead_time_hours, 1) AS avg_lead_time_h,
            ROUND(retry_rate * 100, 1) AS retry_rate_pct,
            ROUND(rts_rate * 100, 1) AS rts_rate_pct
        FROM mart_dashboard_overview_daily
        ORDER BY date_key
    """
    count = _export_query(con, daily_query, export_dir / "daily_trend.csv")
    print(f"  daily_trend: {count} rows")

    # 3. Zone heatmap
    zone_query = """
        SELECT
            date_key,
            operational_zone,
            delivered_shipments AS total_delivered,
            ROUND(first_attempt_success_rate * 100, 1) AS first_attempt_pct,
            ROUND(avg_attempt_count_delivered, 2) AS avg_attempts,
            ROUND(customer_failure_rate * 100, 1) AS customer_fail_pct,
            ROUND(address_failure_rate * 100, 1) AS address_fail_pct,
            ROUND(weather_failure_rate * 100, 1) AS weather_fail_pct,
            ROUND(sla_breach_rate * 100, 1) AS sla_breach_pct,
            ROUND(retry_rate * 100, 1) AS retry_rate_pct
        FROM mart_dashboard_zone_daily
        ORDER BY date_key, operational_zone
    """
    count = _export_query(con, zone_query, export_dir / "zone_heatmap.csv")
    print(f"  zone_heatmap: {count} rows")

    # 4. Hub performance summary
    hub_query = """
        SELECT
            date_key,
            hub_id,
            inbound_shipments AS total_inbound,
            outbound_shipments AS total_outbound,
            backlog_end_of_day,
            ROUND(hub_load_ratio_avg, 3) AS avg_load_ratio,
            ROUND(avg_dispatch_delay_hours, 1) AS avg_dispatch_h,
            ROUND(backlog_aging_avg_hours, 1) AS backlog_aging_h,
            ROUND(sla_breach_rate * 100, 1) AS sla_breach_pct
        FROM mart_dashboard_hub_daily
        ORDER BY date_key, hub_id
    """
    count = _export_query(con, hub_query, export_dir / "hub_summary.csv")
    print(f"  hub_summary: {count} rows")

    # 5. Failure reason distribution
    failure_query = """
        SELECT
            date_key,
            operational_zone,
            failure_reason_code,
            failed_attempt_count AS total_failures,
            ROUND(share_of_failures * 100.0, 1) AS pct_of_zone_day
        FROM mart_dashboard_failure_daily
        ORDER BY date_key, operational_zone, total_failures DESC
    """
    count = _export_query(con, failure_query, export_dir / "failure_distribution.csv")
    print(f"  failure_distribution: {count} rows")

    # 6. Weather impact
    weather_query = """
        SELECT
            o.delivery_zone AS operational_zone,
            s.rain_intensity_at_last_mile AS weather_condition,
            COUNT(*) AS shipment_count,
            ROUND(AVG(CASE WHEN s.is_sla_breached THEN 1.0 ELSE 0.0 END) * 100, 1) AS sla_breach_pct,
            ROUND(AVG(s.lead_time_hours), 1) AS avg_lead_time_h
        FROM stg_shipments s
        JOIN stg_orders o ON s.order_id = o.order_id
        WHERE s.final_outcome != 'cancelled'
        GROUP BY o.delivery_zone, s.rain_intensity_at_last_mile
        ORDER BY operational_zone, weather_condition
    """
    count = _export_query(con, weather_query, export_dir / "weather_impact.csv")
    print(f"  weather_impact: {count} rows")

    con.close()
    print(f"\nDone! {len(list(export_dir.glob('*.csv')))} CSV files in: {export_dir}")
    print("\nCac buoc tiep theo:")
    print("  1. Mo Google Sheets moi (sheets.new)")
    print("  2. File -> Import -> Upload cac file CSV")
    print("  3. Mo Looker Studio (lookerstudio.google.com)")
    print("  4. Blank Report -> Add data -> Google Sheets")
    print("  5. Chon sheet vua import, build charts")


def main() -> None:
    parser = argparse.ArgumentParser(description="Export mart data to CSV for Looker Studio.")
    parser.add_argument("--root", default=".", help="Project root directory")
    args = parser.parse_args()
    export(Path(args.root).resolve())


if __name__ == "__main__":
    main()
