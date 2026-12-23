# duckdb==2.0.0; написано для статьи: генератор синтетики 10 млн строк в CSV и Parquet
import os
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from bench.common import duck_connect, DATA, main_guard  # noqa: E402

# Число строк можно уменьшить для быстрой проверки: BENCH_ROWS=1000000
ROWS = int(os.environ.get("BENCH_ROWS") or 10_000_000)
USERS = 2_000_000  # ключ высокой кардинальности


def main():
    DATA.mkdir(exist_ok=True)
    con = duck_connect()
    # Таблица событий; ts растёт с event_id, поэтому zonemaps по ts работают.
    # Период одинаков при любом BENCH_ROWS, иначе фильтр шага 3 не найдёт строк; при 10 млн шаг 3 секунды
    con.execute(f"""
        CREATE TABLE events AS
        SELECT i AS event_id,
               (hash(i) % {USERS})::BIGINT AS user_id,
               ['click','view','buy','cart','search'][(1 + i % 5)::INTEGER] AS category,
               round((hash(i * 7) % 100000)::DOUBLE / 100.0, 2) AS amount,
               TIMESTAMP '2026-01-01' + to_seconds(i * 30000000 // {ROWS}) AS ts
        FROM range({ROWS}) t(i)
    """)
    con.execute(f"""
        CREATE TABLE users AS
        SELECT i::BIGINT AS user_id,
               'C' || lpad((i % 20)::VARCHAR, 2, '0') AS country,
               (2015 + i % 11)::INTEGER AS signup_year
        FROM range({USERS}) t(i)
    """)
    t0 = time.perf_counter()
    con.execute("COPY events TO 'data/events.parquet' (FORMAT parquet, COMPRESSION zstd)")
    con.execute("COPY events TO 'data/events.csv' (HEADER true)")
    con.execute("COPY users TO 'data/users.parquet' (FORMAT parquet, COMPRESSION zstd)")
    print(f"запись заняла {time.perf_counter() - t0:.1f} s, строк events {ROWS}, users {USERS}")
    for f in ("events.parquet", "events.csv", "users.parquet"):
        p = DATA / f
        print(f"{p.as_posix()}: {p.stat().st_size / 2**20:.1f} MiB")
    rg = con.execute("SELECT count(DISTINCT row_group_id) FROM parquet_metadata('data/events.parquet')").fetchone()[0]
    print(f"row groups в data/events.parquet: {rg}")


if __name__ == "__main__":
    main_guard(main)
