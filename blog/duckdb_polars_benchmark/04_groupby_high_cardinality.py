# duckdb==2.0.0 polars==2.1.0 pyarrow==21.0.0; написано для статьи: сценарий 3, group by по 2 млн ключей
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from bench.common import pl, duck_connect, bench, report, require_data, check_close, duck_explain_analyze, to_arrow, main_guard  # noqa: E402

SQL = """SELECT user_id, count(*) AS n, sum(amount) AS s, max(ts) AS last_ts
         FROM read_parquet('data/events.parquet') GROUP BY user_id"""


def polars_lf():
    return (pl.scan_parquet("data/events.parquet")
            .group_by("user_id")
            .agg(pl.len().alias("n"), pl.col("amount").sum().alias("s"), pl.col("ts").max().alias("last_ts")))


def main():
    require_data("events.parquet")
    con = duck_connect()
    print("DEMO-сценарий 3: group by user_id, результат ~2 млн строк материализуется")
    # Оба движка отдают полный результат в Arrow-память, чтобы сравнение было честным
    d_med, d_t, d_res = bench(lambda: to_arrow(con.execute(SQL)))
    p_med, p_t, p_res = bench(lambda: polars_lf().collect())
    print(f"групп: DuckDB {d_res.num_rows}, Polars {p_res.height}")
    if d_res.num_rows != p_res.height:
        print("РАСХОЖДЕНИЕ числа групп")
        sys.exit(3)
    check_close("sum(s)", pl.from_arrow(d_res)["s"].sum(), p_res["s"].sum())
    report("s3_groupby_high_cardinality", d_med, d_t, p_med, p_t,
           duck_explain_analyze(con, SQL), polars_lf().explain())


if __name__ == "__main__":
    main_guard(main)
