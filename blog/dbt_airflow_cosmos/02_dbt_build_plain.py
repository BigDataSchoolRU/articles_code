# Базовый путь без Airflow: dbt debug и dbt build, проверка таблиц в DuckDB. dbt-core 1.12.8, dbt-duckdb 1.12.0. Написан для статьи.
from pathlib import Path

import duckdb

from lib.env import dbt, fail, human, tail

rc, out, secs = dbt("--version")
print(tail(out, 6))

# сам dbt build создаёт и target/manifest.json, он нужен режиму VIRTUALENV
rc, out, secs = dbt("build")
print(tail(out, 30))
print(f"dbt build: rc={rc}, {secs:.1f} с")
if rc != 0:
    fail("dbt build завершился с ошибкой")

con = duckdb.connect("data/jaffle.duckdb", read_only=True)
for t in ("customers", "orders"):
    n = con.execute(f"select count(*) from {t}").fetchone()[0]
    print(f"таблица {t}: {n} строк")
con.close()
print(f"файл data/jaffle.duckdb: {human(Path('data/jaffle.duckdb').stat().st_size)}")

if not Path("dbt_project/target/manifest.json").exists():
    fail("нет manifest.json")
print("manifest.json найден")
