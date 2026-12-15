# duckdb==2.0.0 polars==2.1.0 pyarrow==21.0.0; написано для статьи: обмен результатом через Arrow
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from bench.common import pl, duck_connect, require_data, to_arrow, main_guard  # noqa: E402


def main():
    require_data("events.parquet")
    con = duck_connect()
    # DuckDB -> Arrow -> Polars: pl.from_arrow не копирует буферы колонок фиксированной ширины
    tbl = to_arrow(con.execute("SELECT user_id, amount FROM read_parquet('data/events.parquet')"))
    t0 = time.perf_counter()
    df = pl.from_arrow(tbl)
    dt = time.perf_counter() - t0
    print(f"DuckDB -> Arrow: {tbl.num_rows} строк, {tbl.nbytes / 2**20:.1f} MiB")
    print(f"Arrow -> Polars pl.from_arrow: {dt * 1000:.2f} ms")
    # Polars -> DuckDB: replacement scan видит переменную df по имени
    t0 = time.perf_counter()
    top = con.execute("SELECT user_id, sum(amount) s FROM df GROUP BY user_id ORDER BY s DESC LIMIT 3").fetchall()
    print(f"DuckDB SQL по Polars DataFrame: {(time.perf_counter() - t0):.3f} s, топ-3 {top}")
    ok = df.height == tbl.num_rows
    print("обмен через Arrow:", "ok" if ok else "РАСХОЖДЕНИЕ")
    sys.exit(0 if ok else 3)


if __name__ == "__main__":
    main_guard(main)
