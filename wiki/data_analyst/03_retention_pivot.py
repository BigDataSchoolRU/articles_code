# Python 3.12.5, psycopg 3.2.1, pandas 2.2.2; скрипт по брифу, вывод берётся из прогона на синтетике
"""Шаг 3. Читаем результат когортного запроса и строим pivot-таблицу удержания."""
from pathlib import Path

import pandas as pd
import psycopg

# Тот же SQL, что в 02_cohort_retention.sql: один источник истины для запроса
SQL = (Path(__file__).parent / "02_cohort_retention.sql").read_text(encoding="utf-8")

# Параметры подключения из переменных окружения PGHOST/PGUSER/PGDATABASE (задаёт compose)
with psycopg.connect() as conn, conn.cursor() as cur:
    cur.execute(SQL)
    cols = [d.name for d in cur.description]
    df = pd.DataFrame(cur.fetchall(), columns=cols)

df["retention"] = df["retention"].astype(float)

# Проверки, которые делает аналитик до интерпретации
assert (df.loc[df.month_n == 0, "retention"] == 1.0).all(), "месяц 0 должен быть 1.0"
assert df["retention"].between(0, 1).all(), "retention вне [0, 1]"
# Удержание 100% после месяца 0 почти всегда означает ошибку в данных, а не идеальный продукт
assert (df.loc[df.month_n > 0, "retention"] < 1.0).any(), "после месяца 0 удержание везде 100%: проверьте генерацию данных"

sizes = df[df.month_n == 0].set_index("cohort")["users"].rename("size")
pivot = df.pivot(index="cohort", columns="month_n", values="retention")
report = pd.concat([sizes, (pivot * 100).round(1)], axis=1)

pd.set_option("display.width", 120)
print("Удержание по когортам, % от размера когорты")
print(report.to_string(na_rep="-"))

# Интерпретация: среднее удержание на 1-й месяц по когортам, где этот месяц уже наступил
if 1 not in pivot.columns:
    raise SystemExit(f"нет колонки month_n=1, есть только {list(pivot.columns)}")
m1 = pivot[1].dropna()
print(f"\nСреднее удержание M1: {m1.mean() * 100:.1f}% по {len(m1)} когортам")
