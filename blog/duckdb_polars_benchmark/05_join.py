# duckdb==2.0.0 polars==2.1.0; написано для статьи: сценарий 4, join событий и пользователей
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from bench.common import pl, duck_connect, bench, report, require_data, check_close, duck_explain_analyze, main_guard  # noqa: E402

SQL = """SELECT u.country, count(*) AS n, sum(e.amount) AS s
         FROM read_parquet('data/events.parquet') e
         JOIN read_parquet('data/users.parquet') u USING (user_id)
         WHERE u.signup_year >= 2020
         GROUP BY u.country ORDER BY u.country"""


def polars_lf():
    e = pl.scan_parquet("data/events.parquet")
    u = pl.scan_parquet("data/users.parquet").filter(pl.col("signup_year") >= 2020)
    return (e.join(u, on="user_id", how="inner")
            .group_by("country").agg(pl.len().alias("n"), pl.col("amount").sum().alias("s"))
            .sort("country"))


def main():
    require_data("events.parquet", "users.parquet")
    con = duck_connect()
    print("DEMO-сценарий 4: hash join 10 млн x 2 млн с фильтром по измерению")
    d_med, d_t, d_res = bench(lambda: con.execute(SQL).fetchall())
    p_med, p_t, p_res = bench(lambda: polars_lf().collect())
    check_close("count(*)", sum(r[1] for r in d_res), p_res["n"].sum())
    check_close("sum(amount)", sum(r[2] for r in d_res), p_res["s"].sum())
    report("s4_join", d_med, d_t, p_med, p_t, duck_explain_analyze(con, SQL), polars_lf().explain())


if __name__ == "__main__":
    main_guard(main)
