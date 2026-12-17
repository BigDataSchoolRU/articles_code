# Пин: Python 3, pandas 2.2.3, psycopg2-binary 2.9.10. Происхождение: авторский код по документации pandas (DataFrame.describe, isna, nunique); результат сверки см. в run_output.txt.
import os
import sys

import pandas as pd
import psycopg2


def human(n):
    """Размер в читаемых единицах, шаг 1024."""
    size = float(n)
    for unit in ("Б", "КБ", "МБ", "ГБ"):
        if size < 1024 or unit == "ГБ":
            return f"{size:.2f} {unit}"
        size /= 1024


conn = psycopg2.connect(
    host=os.environ.get("PGHOST", "127.0.0.1"),
    port=int(os.environ.get("PGPORT", "5432")),
    user=os.environ.get("PGUSER", "postgres"),
    dbname=os.environ.get("PGDATABASE", "profiling"),
)
cur = conn.cursor()

# Забираем всю таблицу в память: для 200 тыс. строк это нормально,
# на больших объёмах именно здесь профилирование в pandas перестаёт работать
cur.execute("SELECT id, customer_id, email, phone, age, amount::float8 AS amount, signup_date, country FROM customers_raw")
cols = [d[0] for d in cur.description]
df = pd.DataFrame(cur.fetchall(), columns=cols)

print(f"pandas {pd.__version__}, строк: {len(df)}, память DataFrame: {human(df.memory_usage(deep=True).sum())}")

print("\n== Полнота и кардинальность")
pandas_profile = pd.DataFrame({
    "nulls": df.isna().sum(),
    "null_pct": (df.isna().mean() * 100).round(2),
    "distinct_cnt": df.nunique(),  # NaN/None не учитываются, как count(DISTINCT) в SQL
})
print(pandas_profile.to_string())

print("\n== describe() по числовым столбцам")
print(df[["age", "amount"]].describe(percentiles=[0.5, 0.99]).round(2).to_string())

print("\n== Длины строк")
for c in ("email", "phone", "signup_date"):
    ln = df[c].str.len()
    print(f"{c}: min={int(ln.min())} max={int(ln.max())} empty={(df[c] == '').sum()}")

print("\n== Топ значений country")
print((df["country"].value_counts(dropna=False, normalize=True) * 100).round(2).head(10).to_string())

print("\n== Форматы signup_date")
fmt = pd.Series("other", index=df.index)
fmt[df["signup_date"].str.match(r"^\d{4}-\d{2}-\d{2}$", na=False)] = "YYYY-MM-DD"
fmt[df["signup_date"].str.match(r"^\d{2}\.\d{2}\.\d{4}$", na=False)] = "DD.MM.YYYY"
fmt[df["signup_date"].str.match(r"^\d{2}/\d{2}/\d{4}$", na=False)] = "MM/DD/YYYY"
fmt[df["signup_date"].isna()] = "null"
print(fmt.value_counts().to_string())

print("\n== Дубли")
print(f"строк с повторным customer_id: {df['customer_id'].duplicated().sum()}")

# Сверка с SQL: тот же профиль, посчитанный в СУБД, должен совпасть с pandas
print("\n== Сверка pandas и SQL (nulls, distinct_cnt)")
cur.execute("""
    SELECT e.key,
           count(*) FILTER (WHERE e.value = 'null'::jsonb),
           count(DISTINCT e.value) FILTER (WHERE e.value <> 'null'::jsonb)
    FROM customers_raw t CROSS JOIN LATERAL jsonb_each(to_jsonb(t)) e
    GROUP BY e.key
""")
bad = 0
for key, sql_nulls, sql_distinct in cur.fetchall():
    pd_nulls = int(pandas_profile.loc[key, "nulls"])
    pd_distinct = int(pandas_profile.loc[key, "distinct_cnt"])
    ok = (pd_nulls == sql_nulls) and (pd_distinct == sql_distinct)
    bad += 0 if ok else 1
    print(f"{key}: sql=({sql_nulls}, {sql_distinct}) pandas=({pd_nulls}, {pd_distinct}) {'OK' if ok else 'MISMATCH'}")

conn.close()
sys.exit(1 if bad else 0)
