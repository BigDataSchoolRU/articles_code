# pyspark из образа apache/spark:4.2.1, запуск через spark-submit в контейнере; код написан для статьи, только stdlib
import json
import sys
import time
import urllib.request

from pyspark.sql import SparkSession, functions as F

mode = sys.argv[1]  # off или on: AQE выключен или включён
ROWS = 5_000_000
BASE = "http://localhost:4040/api/v1"

spark = (
    SparkSession.builder.master("local[4]")
    .appName(f"job_aqe_{mode}")
    .config("spark.sql.adaptive.enabled", "true" if mode == "on" else "false")
    .config("spark.sql.shuffle.partitions", "200")
    .config("spark.eventLog.enabled", "true")
    .config("spark.eventLog.dir", "file:///eventlog")
    .getOrCreate()
)
spark.sparkContext.setLogLevel("ERROR")


def fmt(n):
    n = float(n)
    for u in ("Б", "КБ", "МБ", "ГБ"):
        if n < 1024 or u == "ГБ":
            return f"{n:.2f} {u}" if u != "Б" else f"{int(n)} Б"
        n /= 1024


def get(path):
    with urllib.request.urlopen(BASE + path, timeout=10) as r:
        return json.load(r)


print(f"AQE={mode}, строк в таблице фактов: {ROWS}, id как long: ~{fmt(ROWS * 8)} (расчётная оценка, не замер)")

fact = (
    spark.range(ROWS)
    .withColumn("key", (F.col("id") % 1000).cast("int"))
    .withColumn("val", (F.col("id") % 97).cast("int"))
)
dim = spark.createDataFrame([(i, f"name_{i}") for i in range(1000)], ["key", "name"])

agg = fact.groupBy("key").agg(F.sum("val").alias("total"), F.count("*").alias("cnt"))
result = agg.join(dim, "key")

# шаг 1: дерево планов до выполнения
result.explain("formatted")

# два action = два job без AQE; с AQE стадии shuffle уходят отдельными job, их больше
groups = result.count()
top = result.orderBy(F.desc("total")).limit(5).collect()
print(f"action 1: групп {groups}; action 2: строк в топе {len(top)}")

# шаг 2: приложение живо, спрашиваем REST API Web UI
app_id = get("/applications")[0]["id"]
for _ in range(30):
    jobs = get(f"/applications/{app_id}/jobs")
    if len(jobs) >= 2 and all(j["status"] == "SUCCEEDED" for j in jobs):
        break
    time.sleep(1)
stages = get(f"/applications/{app_id}/stages")
done = [s for s in stages if s["status"] == "COMPLETE"]
skipped = [s for s in stages if s["status"] == "SKIPPED"]
res = {
    "app": f"job_aqe_{mode}",
    "jobs": len(jobs),
    "stages_complete": len(done),
    "stages_skipped": len(skipped),
    "tasks": sum(s["numCompleteTasks"] for s in done),
    "shuffle_read": sum(s["shuffleReadBytes"] for s in done),
    "shuffle_write": sum(s["shuffleWriteBytes"] for s in done),
}
for ex in get(f"/applications/{app_id}/sql"):
    plan = get(f"/applications/{app_id}/sql/{ex['id']}").get("planDescription", "")
    print(
        f"sql {ex['id']}: Exchange в описании={plan.count('Exchange')}, "
        f"AQEShuffleRead={plan.count('AQEShuffleRead')}, isFinalPlan=true: {'isFinalPlan=true' in plan}"
    )
print(
    f"live REST: jobs={res['jobs']} stages={res['stages_complete']} (skipped {res['stages_skipped']}) "
    f"tasks={res['tasks']} shuffle read={fmt(res['shuffle_read'])} write={fmt(res['shuffle_write'])}"
)
print("RESULT " + json.dumps(res))

# sc.stop() закрывает журнал событий: приложение станет completed в history server
spark.stop()
