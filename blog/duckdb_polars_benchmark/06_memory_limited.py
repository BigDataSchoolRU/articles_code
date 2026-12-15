# duckdb==2.0.0 polars==2.1.0; написано для статьи: сценарий 5, агрегат при ограниченной памяти
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from bench.common import pl, duck_connect, bench, report, require_data, check_close, duck_explain_analyze, main_guard  # noqa: E402

LIMIT = "256MB"
SPILL = Path("tmp/duckdb_spill")

SQL = """SELECT user_id, category, count(*) AS n, sum(amount) AS s
         FROM read_parquet('data/events.parquet')
         GROUP BY user_id, category ORDER BY s DESC LIMIT 10"""


def polars_lf():
    return (pl.scan_parquet("data/events.parquet")
            .group_by("user_id", "category")
            .agg(pl.len().alias("n"), pl.col("amount").sum().alias("s"))
            .sort("s", descending=True).head(10))


def main():
    require_data("events.parquet")
    SPILL.mkdir(parents=True, exist_ok=True)
    print("DEMO-сценарий 5: group by (user_id, category) ~10 млн групп")
    free = duck_connect()
    # memory_limit действует на buffer manager; temp_directory задаём явно для spill
    lim = duck_connect(memory_limit=LIMIT, temp_directory=SPILL.as_posix(), preserve_insertion_order="false")
    print("DuckDB memory_limit:", lim.execute("SELECT current_setting('memory_limit')").fetchone()[0])
    f_med, f_t, f_res = bench(lambda: free.execute(SQL).fetchall(), runs=3)
    d_med, d_t, d_res = bench(lambda: lim.execute(SQL).fetchall())
    print(f"DuckDB без лимита медиана {f_med:.3f} s, с лимитом {LIMIT} медиана {d_med:.3f} s")
    m_med, m_t, m_res = bench(lambda: polars_lf().collect(), runs=3)
    p_med, p_t, p_res = bench(lambda: polars_lf().collect(engine="streaming"))
    print(f"Polars collect() медиана {m_med:.3f} s, collect(engine='streaming') медиана {p_med:.3f} s")
    check_close("top10 sum", sum(r[3] for r in d_res), p_res["s"].sum())
    check_close("top10 sum без лимита", sum(r[3] for r in f_res), m_res["s"].sum())
    plan_d = duck_explain_analyze(lim, SQL)
    spilled = sum(p.stat().st_size for p in SPILL.rglob("*") if p.is_file())
    print(f"файлов в {SPILL.as_posix()} после запроса: {spilled / 2**20:.1f} MiB (DuckDB чистит temp по завершении)")
    print("сравнение ниже: DuckDB с лимитом против Polars streaming")
    report("s5_memory_limited", d_med, d_t, p_med, p_t, plan_d, polars_lf().explain(engine="streaming")
           if "engine" in pl.LazyFrame.explain.__code__.co_varnames else polars_lf().explain(),
           extra={"duckdb_unlimited_s": f_med, "polars_in_memory_s": m_med, "memory_limit": LIMIT})


if __name__ == "__main__":
    main_guard(main)
