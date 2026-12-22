# 04_compare_table.py: только стандартная библиотека. Сводная таблица из results/*.json, созданных демо 02 и 03.
# Результат неофициальный: это не TPC-H benchmark по спецификации, данные расширения tpch слегка отличаются от неё.
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "lib"))
from tpch_common import load_json, fmt_size, fail

d = load_json("duckdb_timings.json")
s = load_json("spark_timings.json")

print(f"{'Q':>3} {'duck cold':>10} {'duck warm':>10} {'spark cold':>11} {'spark warm':>11} {'warm s/d':>9}")
ratios = []
for n in sorted(d["queries"], key=int):
    if n not in s["queries"]:
        fail(f"в замере Spark нет Q{n}")
    a, b = d["queries"][n], s["queries"][n]
    r = b["warm"] / a["warm"] if a["warm"] > 0 else float("nan")
    ratios.append(r)
    print(f"{int(n):>3} {a['cold']:>10.3f} {a['warm']:>10.3f} {b['cold']:>11.3f} {b['warm']:>11.3f} {r:>9.1f}")

sum_d = sum(v["warm"] for v in d["queries"].values())
sum_s = sum(v["warm"] for v in s["queries"].values())
geo = math.exp(sum(math.log(r) for r in ratios if r > 0) / len(ratios))
print(f"сумма warm: DuckDB {sum_d:.2f} с, Spark {sum_s:.2f} с")
print(f"отношение сумм Spark/DuckDB: {sum_s / sum_d:.1f}, геометрическое среднее по запросам: {geo:.1f}")
print(f"старт SparkSession отдельно: {s['startup']:.2f} с")
print(f"пик RSS: DuckDB {fmt_size(d['peak_rss'])}, Spark JVM {fmt_size(s['peak_rss'])}")
print("оговорка: одна машина, SF 1, Parquet из расширения tpch, 4 потока у обоих; результат неофициальный")
print("OK")
