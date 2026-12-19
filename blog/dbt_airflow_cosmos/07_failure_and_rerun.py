# Граничный случай: намеренно упавшая модель, перезапуск одной задачи и полный перезапуск. Airflow 3.4.1, astronomer-cosmos 1.16.1. Написан для статьи.
import re
from pathlib import Path

from lib.env import DAG_DATE, airflow, fail, task_ids

model = Path("dbt_project/models/staging/stg_orders.sql")
original = model.read_text()

# ломаем SQL модели
model.write_text("select from this is not sql\n")
try:
    rc, out, secs = airflow("dags", "test", "cosmos_local_dag", DAG_DATE)
finally:
    model.write_text(original)
print(f"прогон со сломанной stg_orders: rc={rc}, {secs:.1f} с")
if rc == 0:
    fail("ожидалось падение, но прогон прошёл")
hits = [l.strip()[:300] for l in out.splitlines() if re.search(r"error|failed|upstream_failed", l, re.I)]
for l in hits[:12]:
    print(f"  {l}")
print("падение наблюдено, модель восстановлена")

# перезапуск на уровне модели: одна задача, остальные не трогаем
_, ids, _ = task_ids("cosmos_local_dag")
cand = [i for i in ids if "stg_orders" in i and "run" in i]
if not cand:
    fail(f"не нашли run-задачу stg_orders среди {ids}")
rc, out, secs = airflow("tasks", "test", "cosmos_local_dag", cand[0], DAG_DATE)
print(f"перезапуск одной задачи {cand[0]}: rc={rc}, {secs:.1f} с")
if rc != 0:
    print(out[-3000:])
    fail("перезапуск задачи упал")

rc, out, secs = airflow("dags", "test", "cosmos_local_dag", DAG_DATE)
print(f"полный перезапуск DAG: rc={rc}, {secs:.1f} с")
if rc != 0:
    print(out[-3000:])
    fail("полный перезапуск упал")
print("восстановление подтверждено")
