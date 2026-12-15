# duckdb==2.0.0 polars==2.1.0; написано для статьи: сводная таблица и планы для наибольшего разрыва
import sys
import json
from pathlib import Path

RESULTS = Path("results")


def main():
    files = sorted(RESULTS.glob("s*.json"))
    if not files:
        print("нет results/s*.json: сценарии 02-06 не отработали")
        sys.exit(2)
    rows = [json.loads(f.read_text()) for f in files]
    print(f"{'сценарий':32} {'DuckDB, s':>10} {'Polars, s':>10} {'разрыв':>8}  быстрее")
    for r in rows:
        print(f"{r['scenario']:32} {r['duckdb_median_s']:10.3f} {r['polars_median_s']:10.3f} x{r['ratio']:7.2f}  {r['faster']}")
    missing = {"s1_csv_aggregate", "s2_parquet_pushdown", "s3_groupby_high_cardinality", "s4_join", "s5_memory_limited"} - {r["scenario"] for r in rows}
    if missing:
        print("не запускались, в таблицу не входят:", ", ".join(sorted(missing)))
    top = max(rows, key=lambda r: r["ratio"])
    print(f"\nнаибольший разрыв: {top['scenario']} x{top['ratio']:.2f} в пользу {top['faster']}")
    print("\n--- DuckDB EXPLAIN ANALYZE ---")
    print(top["duckdb_plan"])
    print("\n--- Polars LazyFrame.explain() ---")
    print(top["polars_plan"])
    sys.exit(1 if missing else 0)


if __name__ == "__main__":
    main()
