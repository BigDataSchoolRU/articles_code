# Прогон DbtDag в ExecutionMode.VIRTUALENV: первый запуск ставит dbt в отдельный venv, второй переиспользует. Airflow 3.4.1, astronomer-cosmos 1.16.1. Написан для статьи.
from lib.env import DAG_DATE, airflow, fail, record, tail, task_ids

rc, ids, raw = task_ids("cosmos_virtualenv_dag")
if rc != 0:
    print(tail(raw, 30))
    fail("не удалось получить задачи cosmos_virtualenv_dag")

# режим зависит от сети и pip на машине: неудачу показываем как наблюдение, остальные шаги от неё не зависят
for attempt in ("первый запуск (venv создаётся)", "второй запуск (venv есть)"):
    rc, out, secs = airflow("dags", "test", "cosmos_virtualenv_dag", DAG_DATE, timeout=3000)
    print(f"--- {attempt}: хвост лога ---")
    print(tail(out, 10 if rc == 0 else 60))
    print(f"{attempt}: rc={rc}, {secs:.1f} с, задач {len(ids)}")
    if rc != 0:
        print("итог VIRTUALENV: прогон не прошёл, причина в хвосте лога выше")
        break
    record("cosmos_virtualenv_dag_" + ("cold" if "первый" in attempt else "warm"), secs, len(ids))
else:
    print("итог VIRTUALENV: оба запуска прошли")
