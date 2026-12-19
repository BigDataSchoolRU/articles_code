# Инициализация Airflow (SQLite), время импорта каждого DAG-файла и число задач через airflow tasks list. Airflow 3.4.1, astronomer-cosmos 1.16.1. Написан для статьи.
import sys
from pathlib import Path

from lib.env import airflow, fail, run, tail, task_ids

rc, out, secs = airflow("db", "migrate")
print(tail(out, 3))
print(f"airflow db migrate: rc={rc}, {secs:.1f} с")
if rc != 0:
    fail("db migrate")

# импортируем каждый DAG-файл отдельным процессом: видно время парсинга и причину, если файл не разобрался
print("--- импорт DAG-файлов ---")
broken = []
for f in sorted(Path("airflow_dags").glob("*.py")):
    rc, out, secs = run([sys.executable, "-c", "import runpy, sys; runpy.run_path(sys.argv[1])", str(f)])
    print(f"{f.name}: rc={rc}, {secs:.1f} с")
    if rc != 0:
        broken.append(f.name)
        print(tail(out, 30))
if broken:
    fail(f"не импортируются: {', '.join(broken)}")

counts = {}
for dag_id in ("cosmos_local_dag", "cosmos_taskgroup_dag", "cosmos_virtualenv_dag", "bash_dbt_build_dag"):
    rc, ids, raw = task_ids(dag_id)
    if rc != 0 or not ids:
        print(tail(raw, 40))
        fail(f"tasks list для {dag_id}, rc={rc}")
    counts[dag_id] = len(ids)
    print(f"{dag_id}: {len(ids)} задач")
    for i in ids:
        print(f"  {i}")

if counts["bash_dbt_build_dag"] != 1:
    fail("в bash-DAG ожидалась ровно 1 задача")
print(f"итого: Cosmos {counts['cosmos_local_dag']} задач против 1 у BashOperator")
