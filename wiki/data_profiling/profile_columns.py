# duckdb 1.5.5, Python 3.12.13, прогнано на стенде 2026-12-12
"""Профиль столбцов: SUMMARIZE, частоты значений, шаблоны и проверка типа."""
import time
from pathlib import Path

import duckdb

DATA = Path(__file__).resolve().parent / "data"
con = duckdb.connect()
con.execute(f"CREATE TABLE orders AS SELECT * FROM read_csv('{DATA / 'orders.csv'}')")
con.execute(f"CREATE TABLE customers AS SELECT * FROM read_csv('{DATA / 'customers.csv'}')")

# 1. SUMMARIZE: тип, min/max, приближённая кардинальность и доля NULL за один запрос
print("--- SUMMARIZE orders ---")
cols = "column_name, column_type, min, max, approx_unique, count, null_percentage"
print(con.sql(f"SELECT {cols} FROM (SUMMARIZE orders)").fetchdf().to_string(index=False))
print("\n--- SUMMARIZE customers ---")
print(con.sql(f"SELECT {cols} FROM (SUMMARIZE customers)").fetchdf().to_string(index=False))

# 2. Частоты значений: справочный столбец должен иметь короткий и чистый список
print("\n--- Частоты status ---")
print(con.sql("SELECT status, count(*) AS n FROM orders GROUP BY status ORDER BY n DESC").fetchdf().to_string(index=False))

# 3. Шаблоны: цифры заменяем на 9, буквы на A, и считаем, сколько разных форм у значения
print("\n--- Шаблоны phone ---")
print(con.sql("""
    SELECT regexp_replace(regexp_replace(phone, '[0-9]', '9', 'g'), '[A-Za-z]', 'A', 'g') AS pattern,
           count(*) AS n
    FROM customers GROUP BY pattern ORDER BY n DESC
""").fetchdf().to_string(index=False))
print("\n--- Шаблоны order_date ---")
print(con.sql("""
    SELECT regexp_replace(order_date, '[0-9]', '9', 'g') AS pattern, count(*) AS n
    FROM orders GROUP BY pattern ORDER BY n DESC
""").fetchdf().to_string(index=False))

# 4. Проверка типа: сколько значений не приводится к DATE и сколько сумм меньше нуля
print("\n--- Проверка типа и диапазона ---")
print(con.sql("""
    SELECT count(*) FILTER (WHERE try_cast(order_date AS DATE) IS NULL) AS not_a_date,
           count(*) FILTER (WHERE amount < 0) AS negative_amount
    FROM orders
""").fetchdf().to_string(index=False))

# 5. Цена точности: приближённая кардинальность против точной на 10 млн строк
con.execute("CREATE TABLE big AS SELECT range AS id, range % 1000003 AS g, random() AS x FROM range(10000000)")
t = time.perf_counter()
approx = con.sql("SELECT approx_unique FROM (SUMMARIZE big) WHERE column_name = 'g'").fetchone()[0]
t_sum = time.perf_counter() - t
t = time.perf_counter()
exact = con.sql("SELECT count(DISTINCT g) FROM big").fetchone()[0]
t_exact = time.perf_counter() - t
print(f"\n--- 10 млн строк ---\nSUMMARIZE по 3 столбцам: {t_sum:.3f} с, approx_unique(g) = {approx}")
print(f"count(DISTINCT g): {t_exact:.3f} с, точно = {exact}, ошибка оценки {abs(approx - exact) / exact:.2%}")
t = time.perf_counter()
hll = con.sql("SELECT approx_count_distinct(g) FROM big").fetchone()[0]
print(f"approx_count_distinct(g) отдельно: {time.perf_counter() - t:.3f} с, оценка = {hll}")
