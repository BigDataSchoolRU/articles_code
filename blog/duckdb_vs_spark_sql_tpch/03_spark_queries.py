# 03_spark_queries.py: pyspark==4.2.1 (нужна JDK 17+). Те же 22 запроса на тех же Parquet; методика замера своя.
# Базовый путь: старт SparkSession отдельно, cold и warm, правки синтаксиса фиксируются, сверка с эталонами и Q4.
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "lib"))
from tpch_common import (THREADS, MEM_GB, WARM_REPEATS, Q4_EXPECTED, fmt_size, fail, clean, need_java,
                         need_data, load_queries, load_answers, compare_answer, median,
                         peak_rss_self, peak_rss_children, save_json, make_spark,
                         register_spark_views, run_spark_query)

need_java()
need_data()
queries, answers = load_queries(), load_answers()

SHUFFLE = 8  # явно: для SF 1 и 4 ядер дефолтные 200 партиций избыточны
t0 = time.perf_counter()
try:
    spark = make_spark(SHUFFLE)
    spark.range(1).count()  # форсируем запуск JVM и первый job
except Exception as e:
    fail(f"не удалось запустить Spark: {e}")
startup = time.perf_counter() - t0
import pyspark
print(f"pyspark {pyspark.__version__}, local[{THREADS}], driver.memory={MEM_GB}g, shuffle.partitions={SHUFFLE}")
print(f"старт SparkSession: {startup:.2f} с (в замер запросов не входит)")

register_spark_views(spark)

res, bad, all_fixes = {}, [], set()
for n, sql in queries.items():
    try:
        t0 = time.perf_counter()
        rows, fixes = run_spark_query(spark, sql)
        cold = time.perf_counter() - t0
        warm = []
        for _ in range(WARM_REPEATS):
            t0 = time.perf_counter()
            run_spark_query(spark, sql)
            warm.append(time.perf_counter() - t0)
    except Exception as e:
        print(f"Q{n:02d} ОШИБКА: {clean(e)}")
        bad.append(n)
        continue
    for f in fixes:
        all_fixes.add(f"Q{n:02d}: {f}")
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

print("правки синтаксиса: " + ("; ".join(sorted(all_fixes)) if all_fixes else "не потребовались"))
peak = max(peak_rss_children(), peak_rss_self())
print(f"пик RSS JVM Spark: {fmt_size(peak)}")
print(f"сумма warm: {sum(v['warm'] for v in res.values()):.2f} с")
save_json("spark_timings.json", {"queries": res, "startup": startup, "peak_rss": peak, "fixes": sorted(all_fixes)})
spark.stop()
if bad:
    fail(f"проблемные запросы: {bad}")
print("OK: 22 запроса, все сверены с tpch_answers()")
