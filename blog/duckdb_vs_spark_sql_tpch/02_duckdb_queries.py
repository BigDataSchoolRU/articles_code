# 02_duckdb_queries.py: duckdb==2.0.1. Замер 22 запросов TPC-H на Parquet из 01; методика замера своя.
# Базовый путь: первый запуск (cold), 3 повтора (warm, медиана), сверка с tpch_answers() и Q4.
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "lib"))
from tpch_common import (TABLES, DATA_DIR, THREADS, MEM_GB, WARM_REPEATS, Q4_EXPECTED, fmt_size, fail, clean,
                         need_data, load_queries, load_answers, split_statements, compare_answer,
                         median, peak_rss_self, save_json)

import duckdb

need_data()
queries, answers = load_queries(), load_answers()

con = duckdb.connect()
# Те же ресурсы, что у Spark: 4 потока, 4 ГБ
con.execute(f"SET threads={THREADS}")
con.execute(f"SET memory_limit='{MEM_GB}GB'")
for t in TABLES:
    con.execute(f"CREATE VIEW {t} AS SELECT * FROM read_parquet('{DATA_DIR / t}/*.parquet')")
print(f"duckdb {duckdb.__version__}, threads={THREADS}, memory_limit={MEM_GB} ГБ")


def run(sql):
    rows = None
    for stmt in split_statements(sql):
        cur = con.execute(stmt)
        if cur.description:
            rows = cur.fetchall()
    return rows


res, bad = {}, []
for n, sql in queries.items():
    con.execute("DROP VIEW IF EXISTS revenue0")  # Q15 создаёт представление
    try:
        t0 = time.perf_counter()
        rows = run(sql)
        cold = time.perf_counter() - t0
        warm = []
        for _ in range(WARM_REPEATS):
            t0 = time.perf_counter()
            run(sql)
            warm.append(time.perf_counter() - t0)
    except Exception as e:
        print(f"Q{n:02d} ОШИБКА: {clean(e)}")
        bad.append(n)
        continue
    ok, why = compare_answer(rows, answers[n])
    if not ok:
        bad.append(n)
    res[n] = {"cold": cold, "warm": median(warm), "rows": len(rows), "match": ok}
    print(f"Q{n:02d} cold {cold:.3f} с, warm {median(warm):.3f} с, строк {len(rows)}, "
          f"эталон {'совпал' if ok else 'РАСХОЖДЕНИЕ ' + why}")
    if n == 4:
        got = [int(r[1]) for r in rows]
        print(f"Q04 PRAGMA-сверка: {got} {'ok' if got == Q4_EXPECTED else 'НЕ СОВПАЛО'}")
        if got != Q4_EXPECTED and 4 not in bad:
            bad.append(4)

peak = peak_rss_self()
print(f"пик RSS процесса DuckDB: {fmt_size(peak)}")
print(f"сумма warm: {sum(v['warm'] for v in res.values()):.2f} с")
save_json("duckdb_timings.json", {"queries": res, "peak_rss": peak})
if bad:
    fail(f"проблемные запросы: {bad}")
print("OK: 22 запроса, все сверены с tpch_answers()")
