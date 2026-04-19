"""SQL runner — thuc thi SQL files trong DuckDB voi processed parquet data.

Doc tat ca .sql files tu thu muc layer (staging/marts/qa), thuc thi theo thu tu
alphabet, voi processed parquet duoc load vao DuckDB view.

Su dung: python -m src.sql_runner --root . --layer staging|marts|qa
"""

from __future__ import annotations

import argparse
import contextlib
import sys
import time
from pathlib import Path

import duckdb

# ---------------------------------------------------------------------------
# Load processed parquet vao DuckDB views
# ---------------------------------------------------------------------------


def _register_views(con: duckdb.DuckDBPyConnection, processed_dir: Path) -> list[str]:
    """Dang ky tat ca parquet files trong processed_dir nhu DuckDB views.

    Ten view = ten file (khong co extension).
    Vi du: data/processed/fct_orders.parquet -> view "fct_orders"

    Args:
        con: DuckDB connection
        processed_dir: Thu muc chua processed parquet files

    Returns:
        Danh sach ten view da dang ky
    """
    registered = []
    for parquet_path in sorted(processed_dir.glob("*.parquet")):
        view_name = parquet_path.stem
        # Dung string interpolation cho path — parquet_path.stem la ten file an toan
        # (chi chua ky tu alphanumeric va dau gach)
        path_str = str(parquet_path).replace("\\", "/")
        con.execute(
            f"CREATE OR REPLACE VIEW \"{view_name}\" AS SELECT * FROM read_parquet('{path_str}')"
        )
        registered.append(view_name)
    return registered


# ---------------------------------------------------------------------------
# Doc va thuc thi SQL files
# ---------------------------------------------------------------------------


def _run_sql_files(
    con: duckdb.DuckDBPyConnection,
    sql_dir: Path,
    layer: str,
) -> list[dict]:
    """Doc va thuc thi tat ca .sql files trong thu muc, sorted alphabet.

    Args:
        con: DuckDB connection
        sql_dir: Thu muc chua SQL files
        layer: Ten layer (staging/marts/qa) de log

    Returns:
        Danh sach dict thong tin ket qua moi file
    """
    sql_files = sorted(sql_dir.glob("*.sql"))
    if not sql_files:
        print(f"  Khong tim thay file .sql nao trong {sql_dir}")
        return []

    results = []
    for sql_path in sql_files:
        file_name = sql_path.name
        sql_text = sql_path.read_text(encoding="utf-8")
        start = time.time()

        try:
            if layer == "qa":
                # QA layer: thuc thi va in ket qua assertion
                res = con.execute(sql_text).fetchall()
                elapsed = time.time() - start
                if res:
                    # Co row = assertion fail
                    print(
                        f"  FAIL {file_name} ({elapsed:.2f}s) — {len(res)} row(s) violates assertion:"
                    )
                    for row in res[:10]:
                        print(f"       {row}")
                    if len(res) > 10:
                        print(f"       ... va {len(res) - 10} dong nua")
                    results.append(
                        {
                            "file": file_name,
                            "status": "FAIL",
                            "rows": len(res),
                            "elapsed": elapsed,
                        }
                    )
                else:
                    print(f"  PASS {file_name} ({elapsed:.2f}s)")
                    results.append(
                        {
                            "file": file_name,
                            "status": "PASS",
                            "rows": 0,
                            "elapsed": elapsed,
                        }
                    )
            else:
                # Staging / Marts: thuc thi CREATE OR REPLACE TABLE
                con.execute(sql_text)
                elapsed = time.time() - start

                # Thu lay so dong cua table vua tao
                # Parse ten table tu SQL (CREATE OR REPLACE TABLE xxx AS)
                table_name = _extract_table_name(sql_text)
                row_count = None
                if table_name:
                    with contextlib.suppress(Exception):
                        result = con.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()
                        if result is not None:
                            row_count = result[0]

                count_str = f" ({row_count} dong)" if row_count is not None else ""
                print(f"  OK   {file_name} -> {table_name}{count_str} ({elapsed:.2f}s)")
                results.append(
                    {
                        "file": file_name,
                        "status": "OK",
                        "table": table_name,
                        "rows": row_count,
                        "elapsed": elapsed,
                    }
                )

        except Exception as exc:
            elapsed = time.time() - start
            print(f"  ERR  {file_name} ({elapsed:.2f}s): {exc}")
            results.append(
                {
                    "file": file_name,
                    "status": "ERROR",
                    "error": str(exc),
                    "elapsed": elapsed,
                }
            )

    return results


def _extract_table_name(sql_text: str) -> str | None:
    """Trich ten table tu cau lenh CREATE OR REPLACE TABLE.

    Ho tro ca CREATE OR REPLACE TABLE va CREATE TABLE.
    """
    import re

    # Match: CREATE OR REPLACE TABLE table_name AS  hoac  CREATE TABLE table_name AS
    m = re.search(
        r"CREATE\s+(?:OR\s+REPLACE\s+)?TABLE\s+(\w+)\s+AS",
        sql_text,
        re.IGNORECASE,
    )
    if m:
        return m.group(1)
    return None


# ---------------------------------------------------------------------------
# Ham chinh
# ---------------------------------------------------------------------------


def run_sql_layer(root: Path, layer: str) -> bool:
    """Chay toan bo SQL files cho mot layer.

    Args:
        root: Thu muc goc project
        layer: Ten layer (staging, marts, qa)

    Returns:
        True neu tat ca thanh cong, False neu co loi
    """
    sql_dir = root / "sql" / layer
    processed_dir = root / "data" / "processed"

    # Validate
    if not sql_dir.is_dir():
        print(f"Loi: Thu muc SQL khong ton tai: {sql_dir}")
        return False
    if not processed_dir.is_dir():
        print(f"Loi: Thu muc processed khong ton tai: {processed_dir}")
        print("  Can chay make phase3 truoc.")
        return False

    layer_labels = {
        "staging": "Staging SQL models",
        "marts": "Mart SQL models",
        "qa": "QA SQL assertions",
    }
    print(f"\n{'=' * 50}")
    print(f"  {layer_labels.get(layer, layer)}")
    print(f"{'=' * 50}")
    print(f"  SQL dir:    {sql_dir}")
    print(f"  Data dir:   {processed_dir}")

    # Mo DuckDB in-memory
    con = duckdb.connect(":memory:")

    # Dang ky processed parquet thanh views
    print("\nDang ky processed views...")
    views = _register_views(con, processed_dir)
    print(f"  {len(views)} view(s): {', '.join(views)}")

    # Neu layer la marts hoac qa, can chay staging truoc de co stg_* tables
    prereq_layer = None
    if layer == "marts" or layer == "qa":
        prereq_layer = "staging"

    if prereq_layer:
        prereq_dir = root / "sql" / prereq_layer
        if prereq_dir.is_dir():
            print(f"\nChay truoc {prereq_layer} (prerequisite cua {layer})...")
            prereq_results = _run_sql_files(con, prereq_dir, prereq_layer)
            prereq_ok = all(r["status"] == "OK" for r in prereq_results)
            if not prereq_ok:
                print(f"  Loi khi chay {prereq_layer} — khong the tiep tuc {layer}.")
                con.close()
                return False

    # Thuc thi SQL files
    print(f"\nThuc thi {layer} SQL files...")
    results = _run_sql_files(con, sql_dir, layer)

    # In tom tat
    print(f"\n--- Tom tat {layer} ---")
    ok_count = sum(1 for r in results if r["status"] in ("OK", "PASS"))
    fail_count = sum(1 for r in results if r["status"] == "FAIL")
    err_count = sum(1 for r in results if r["status"] == "ERROR")
    total_time = sum(r["elapsed"] for r in results)

    print(f"  Tong file:     {len(results)}")
    print(f"  Thanh cong:    {ok_count}")
    if fail_count:
        print(f"  That bai (QA): {fail_count}")
    if err_count:
        print(f"  Loi:           {err_count}")
    print(f"  Thoi gian:     {total_time:.2f}s")

    success = fail_count == 0 and err_count == 0
    if success:
        print("  Ket qua:       TAT CA THANH CONG")
    else:
        print("  Ket qua:       CO LOI — kiem tra lai")

    con.close()
    return success


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Chay SQL files trong DuckDB voi processed parquet data.",
    )
    parser.add_argument(
        "--root",
        default=".",
        help="Thu muc goc project (chua sql/, data/). Mac dinh: .",
    )
    parser.add_argument(
        "--layer",
        required=True,
        choices=["staging", "marts", "qa"],
        help="Layer SQL can chay: staging, marts, hoac qa.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    root = Path(args.root).resolve()
    success = run_sql_layer(root, args.layer)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
