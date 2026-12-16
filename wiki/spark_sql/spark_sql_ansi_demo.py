# Источник: собственный скрипт для Apache Spark 4.0.2 (PySpark, local-режим); поведение ANSI описано в sql-ref-ansi-compliance, вывод даёт только реальный прогон.
from pyspark.sql import SparkSession, DataFrame

spark = (
    SparkSession.builder.master("local[2]")
    .appName("spark_sql_ansi_demo")
    .config("spark.sql.warehouse.dir", "/tmp/warehouse")
    .config("spark.ui.enabled", "true")
    .getOrCreate()
)
spark.sparkContext.setLogLevel("ERROR")


def run(title, query):
    """Выполняет запрос, печатает результат или класс и первую строку исключения."""
    try:
        rows = spark.sql(query).collect()
        print(f"[{title}] OK: {query} -> {[tuple(r) for r in rows]}")
    except Exception as e:
        first = str(e).strip().splitlines()[0][:300] if str(e).strip() else ""
        print(f"[{title}] ОШИБКА {type(e).__name__}: {query} -> {first}")


# 1. Версия и значение ANSI по умолчанию (до любых set)
print("1. spark.version =", spark.version)
print("1. spark.sql.ansi.enabled по умолчанию =", spark.conf.get("spark.sql.ansi.enabled"))

# 2. Связь SQL и DataFrame в обе стороны
df = spark.createDataFrame([(1, "a"), (2, "b"), (3, "c")], ["id", "name"])
df.createOrReplaceTempView("items")  # DataFrame -> имя во временном представлении
res = spark.sql("SELECT id, name FROM items WHERE id >= 2")
print("2. spark.sql вернул DataFrame:", isinstance(res, DataFrame))
print("2. строки:", [tuple(r) for r in res.collect()])
# Результат SQL снова DataFrame: применяем DataFrame API и регистрируем заново
res.filter("id > 2").createOrReplaceTempView("items_filtered")
print("2. из представления, созданного из результата:",
      [tuple(r) for r in spark.sql("SELECT * FROM items_filtered").collect()])

# DDL и DML
try:
    spark.sql("DROP TABLE IF EXISTS demo_t")
    spark.sql("CREATE TABLE demo_t (id INT, name STRING) USING parquet")
    spark.sql("INSERT INTO demo_t VALUES (1, 'x'), (2, 'y')")
    print("2. DDL/DML demo_t:", [tuple(r) for r in spark.sql("SELECT * FROM demo_t ORDER BY id").collect()])
except Exception as e:
    print("2. DDL/DML ОШИБКА", type(e).__name__, str(e).strip().splitlines()[0][:300])

# Запросы, чувствительные к режиму
queries = [
    ("overflow", "SELECT CAST(2147483647 AS INT) + 1 AS r"),
    ("cast", "SELECT CAST('abc' AS INT) AS r"),
    ("reserved", "SELECT 1 AS order"),  # зарезервированное слово как идентификатор
]

# 3. ANSI включён
spark.conf.set("spark.sql.ansi.enabled", "true")
print("3. ansi =", spark.conf.get("spark.sql.ansi.enabled"))
for t, q in queries[:2]:
    run("ansi=true " + t, q)

# 4. ANSI выключен (Hive-совместимое поведение)
spark.conf.set("spark.sql.ansi.enabled", "false")
print("4. ansi =", spark.conf.get("spark.sql.ansi.enabled"))
for t, q in queries[:2]:
    run("ansi=false " + t, q)

# 5. Зарезервированное слово как идентификатор в обоих режимах
for mode in ("true", "false"):
    spark.conf.set("spark.sql.ansi.enabled", mode)
    run(f"ansi={mode} " + queries[2][0], queries[2][1])

spark.stop()
