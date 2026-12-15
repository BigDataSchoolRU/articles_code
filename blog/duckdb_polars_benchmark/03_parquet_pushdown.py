# duckdb==2.0.0 polars==2.1.0; написано для статьи: сценарий 2, Parquet, фильтр и две колонки
import sys
from datetime import datetime
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from bench.common import pl, duck_connect, bench, report, require_data, check_close, duck_explain_analyze, main_guard  # noqa: E402

SQL = """SELECT count(*) AS n, sum(amount) AS s
         FROM read_parquet('data/events.parquet')
         WHERE ts >= TIMESTAMP '2026-06-01' AND ts < TIMESTAMP '2026-06-08'
           AND category = 'buy'"""


def polars_lf():
    return (pl.scan_parquet("data/events.parquet")
            .filter((pl.col("ts") >= datetime(2026, 6, 1)) & (pl.col("ts") < datetime(2026, 6, 8))
                    & (pl.col("category") == "buy"))
            .select(pl.len().alias("n"), pl.col("amount").sum().alias("s")))


def main():
    require_data("events.parquet")
    con = duck_connect()
    print("DEMO-сценарий 2: Parquet + фильтр по ts и category, нужны две колонки")
    d_med, d_t, d_res = bench(lambda: con.execute(SQL).fetchone())
    p_med, p_t, p_res = bench(lambda: polars_lf().collect())
    print(f"строк после фильтра: DuckDB {d_res[0]}, Polars {p_res['n'][0]}")
    check_close("sum(amount)", d_res[1], p_res["s"][0])
    plan_d = duck_explain_analyze(con, SQL)
    plan_p = polars_lf().explain()
    # Ищем следы пушдауна в планах обоих движков
    print("фрагмент плана DuckDB (фильтры в PARQUET_SCAN):")
    for line in plan_d.splitlines():
        if any(k in line for k in ("Filters", "ts>=", "ts<", "category=", "Projections", "PARQUET")):
            print("  " + line.strip())
    print("план Polars (SELECTION/PROJECT внутри Parquet SCAN):")
    print(plan_p)
    report("s2_parquet_pushdown", d_med, d_t, p_med, p_t, plan_d, plan_p)


if __name__ == "__main__":
    main_guard(main)
