# langgraph==1.2.19, psycopg[binary]==3.2.10; фоновый подагент по схеме job_id / check_status / get_result, статус в Postgres (написано для статьи)
import sys
import time
import uuid

from langgraph.checkpoint.memory import MemorySaver

from lib.agent import build_graph, wait_pg
from lib.jobs import check_status, get_result, init, start_job

wait_pg()
init()

job_id = "job-" + uuid.uuid4().hex[:8]
t0 = time.perf_counter()
start_job(job_id, "выручка за квартал", seconds=2)
print(f"задание запущено: {job_id}, статус={check_status(job_id)}")

# Пока подагент работает, главный агент отвечает пользователю
graph = build_graph(MemorySaver())
t = time.perf_counter()
out = graph.invoke({"messages": [("user", "Хочу купить тариф")]}, {"configurable": {"thread_id": "bg"}})
print(f"главный агент ответил за {(time.perf_counter() - t) * 1000:.1f} мс при статусе {check_status(job_id)}: {out['messages'][-1].content}")

status = check_status(job_id)
while status != "done" and time.perf_counter() - t0 < 30:
    time.sleep(0.5)
    status = check_status(job_id)

if status != "done":
    print("задание не завершилось за 30 с")
    sys.exit(1)
print(f"задание завершено через {time.perf_counter() - t0:.1f} с, результат: {get_result(job_id)}")
