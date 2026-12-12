# duckdb 1.5.5, Python 3.12.13, прогнано на стенде 2026-12-12
"""Профиль связей: кандидаты в ключи, функциональная зависимость, включение между таблицами."""
from pathlib import Path

import duckdb

DATA = Path(__file__).resolve().parent / "data"
con = duckdb.connect()
con.execute(f"CREATE TABLE orders AS SELECT * FROM read_csv('{DATA / 'orders.csv'}')")
con.execute(f"CREATE TABLE customers AS SELECT * FROM read_csv('{DATA / 'customers.csv'}')")

# 1. Кандидаты в ключи: столбец уникален и без NULL, если distinct = count(*)
print("--- Кандидаты в ключи ---")
for table in ("orders", "customers"):
    for (col,) in con.sql(f"SELECT column_name FROM (DESCRIBE {table})").fetchall():
        total, distinct, nulls = con.sql(
            f"SELECT count(*), count(DISTINCT {col}), count(*) - count({col}) FROM {table}").fetchone()
        verdict = "КЛЮЧ" if distinct == total and nulls == 0 else ""
        print(f"{table + '.' + col:<22} rows={total:<5} distinct={distinct:<5} nulls={nulls:<3} {verdict}")

print("\n--- Повторы order_id ---")
print(con.sql("""
    SELECT count(*) AS duplicated_ids, sum(n)::INT AS rows_affected
    FROM (SELECT order_id, count(*) AS n FROM orders GROUP BY order_id HAVING count(*) > 1)
""").fetchdf().to_string(index=False))

# 2. Функциональная зависимость city -> region: у города должен быть ровно один регион
print("\n--- Зависимость city -> region ---")
print(con.sql("""
    SELECT city, count(DISTINCT region) AS regions, list(DISTINCT region ORDER BY region) AS values
    FROM customers GROUP BY city ORDER BY city
""").fetchdf().to_string(index=False))
print(con.sql("""
    WITH major AS (                                  -- самый частый регион города считаем правильным
        SELECT city, mode(region) AS region FROM customers GROUP BY city)
    SELECT count(*) AS violating_rows
    FROM customers c JOIN major m USING (city) WHERE c.region <> m.region
""").fetchdf().to_string(index=False))

# 3. Включение orders.customer_id в customers.customer_id: кандидат во внешний ключ
print("\n--- Включение orders.customer_id в customers ---")
print(con.sql("""
    SELECT count(*) AS orders_total,
           count(*) FILTER (WHERE c.customer_id IS NULL) AS orphan_orders,
           round(100.0 * count(*) FILTER (WHERE c.customer_id IS NOT NULL) / count(*), 2) AS coverage_pct
    FROM orders o LEFT JOIN customers c ON o.customer_id = c.customer_id
""").fetchdf().to_string(index=False))
