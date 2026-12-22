# 05_duckdb_memory_limit.py: duckdb==2.0.1. Граничный случай: запросы с крупными join и агрегатами при уменьшении memory_limit.
# Исход (успех, spill на диск или ошибка нехватки памяти) не предсказывается, печатается наблюдённое.
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "lib"))
from tpch_common import TABLES, DATA_DIR, THREADS, need_data, load_queries, split_statements, clean

import duckdb

need_data()
queries = load_queries()
spill = Path("tmp_duckdb_spill")
if spill.exists():
    shutil.rmtree(spill)

print(f"duckdb {duckdb.__version__}, threads={THREADS}")
for limit in ("4GB", "1GB", "256MB", "64MB"):
    con = duckdb.connect()
    con.execute(f"SET threads={THREADS}")
    con.execute(f"SET memory_limit='{limit}'")
    con.execute(f"SET temp_directory='{spill}'")  # сюда DuckDB сбрасывает промежуточные данные
    for t in TABLES:
        con.execute(f"CREATE VIEW {t} AS SELECT * FROM read_parquet('{DATA_DIR / t}/*.parquet')")
    for n in (9, 18, 21):
        t0 = time.perf_counter()
        try:
            for stmt in split_statements(queries[n]):
                cur = con.execute(stmt)
                if cur.description:
                    cur.fetchall()
            print(f"memory_limit={limit} Q{n:02d}: выполнен за {time.perf_counter() - t0:.2f} с")
        except duckdb.Error as e:
            msg = clean(e).replace("\n", " ")
            print(f"memory_limit={limit} Q{n:02d}: {type(e).__name__} после {time.perf_counter() - t0:.2f} с: {msg}")
    con.close()
shutil.rmtree(spill, ignore_errors=True)
print("OK: наблюдения записаны")
