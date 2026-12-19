# Прогон airflow dags test для DbtDag (LOCAL) и DbtTaskGroup, замер времени. Airflow 3.4.1, astronomer-cosmos 1.16.1. Написан для статьи.
from lib.env import DAG_DATE, airflow, fail, record, tail, task_ids

bad = False
for dag_id in ("cosmos_local_dag", "cosmos_taskgroup_dag"):
    _, ids, _ = task_ids(dag_id)
    rc, out, secs = airflow("dags", "test", dag_id, DAG_DATE)
    print(f"--- {dag_id}: хвост лога ---")
    print(tail(out, 15 if rc == 0 else 60))
    print(f"{dag_id}: rc={rc}, {secs:.1f} с, задач {len(ids)}")
    record(dag_id, secs, len(ids))
    bad = bad or rc != 0
if bad:
    fail("dags test упал")
