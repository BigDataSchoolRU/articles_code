# Базовая линия BashOperator (dbt build одной задачей) и сводная таблица времени. Airflow 3.4.1, dbt-core 1.12.8. Написан для статьи.
import json
from pathlib import Path

from lib.env import DAG_DATE, airflow, fail, record, tail

rc, out, secs = airflow("dags", "test", "bash_dbt_build_dag", DAG_DATE)
print(tail(out, 15 if rc == 0 else 90))
print(f"bash_dbt_build_dag: rc={rc}, {secs:.1f} с")
if rc != 0:
    fail("bash-DAG упал")
record("bash_dbt_build_dag", secs, 1)

data = json.loads(Path("timings.json").read_text())
print(f"{'DAG':<30}{'задач':>7}{'секунд':>10}")
for k, v in data.items():
    print(f"{k:<30}{v['tasks']!s:>7}{v['seconds']:>10}")
print("примечание: разница во времени включает парсинг проекта и старт dbt на каждую задачу")
