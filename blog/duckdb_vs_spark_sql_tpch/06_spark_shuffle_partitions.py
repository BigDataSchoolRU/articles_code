# 06_spark_shuffle_partitions.py: pyspark==4.2.1 (нужна JDK 17+). Продвинутый случай: влияние spark.sql.shuffle.partitions на SF 1.
# Значения 4, 8, 200 (200 это значение по умолчанию). Запросы Q1, Q9, Q18, замер свой.
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "lib"))
from tpch_common import (need_java, need_data, load_queries, make_spark, register_spark_views,
                         run_spark_query, median, fail, THREADS)

need_java()
need_data()
queries = load_queries()
try:
    spark = make_spark(8)
    register_spark_views(spark)
except Exception as e:
    fail(f"не удалось запустить Spark: {e}")

print(f"local[{THREADS}], AQE (spark.sql.adaptive.enabled) = {spark.conf.get('spark.sql.adaptive.enabled')}")
for parts in (4, 8, 200):
    spark.conf.set("spark.sql.shuffle.partitions", str(parts))
    for n in (1, 9, 18):
        times = []
        for _ in range(3):
            t0 = time.perf_counter()
            run_spark_query(spark, queries[n])
            times.append(time.perf_counter() - t0)
        print(f"shuffle.partitions={parts:>3} Q{n:02d}: медиана {median(times):.3f} с (мин {min(times):.3f}, макс {max(times):.3f})")
spark.stop()
print("OK")
