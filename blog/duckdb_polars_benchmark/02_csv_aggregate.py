# duckdb==2.0.0 polars==2.1.0; написано для статьи: сценарий 1, чтение CSV и агрегат
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from bench.common import pl, duck_connect, bench, report, require_data, check_close, duck_explain_analyze, main_guard  # noqa: E402

SQL = """SELECT category, count(*) AS n, sum(amount) AS s
         FROM read_csv('data/events.csv') GROUP BY category ORDER BY category"""


def polars_lf():
    # CSV: колонок-пропусков в файле нет, парсер всё равно читает каждую строку целиком
    return (pl.scan_csv("data/events.csv", try_parse_dates=True)
            .group_by("category").agg(pl.len().alias("n"), pl.col("amount").sum().alias("s"))
            .sort("category"))


def main():
    require_data("events.csv")
    con = duck_connect()
    print("DEMO-сценарий 1: CSV -> group by category")
    d_med, d_t, d_res = bench(lambda: con.execute(SQL).fetchall())
    p_med, p_t, p_res = bench(lambda: polars_lf().collect())
    check_close("sum(amount)", sum(r[2] for r in d_res), p_res["s"].sum())
    report("s1_csv_aggregate", d_med, d_t, p_med, p_t,
           duck_explain_analyze(con, SQL), polars_lf().explain())


if __name__ == "__main__":
    main_guard(main)
