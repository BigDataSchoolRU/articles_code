# langgraph==1.2.19, langgraph-checkpoint-postgres==3.3.0; каждый вызов агента отдельным процессом, состояние в PostgreSQL, замер времени (написано для статьи)
import json
import subprocess
import sys
import time
import uuid
from pathlib import Path

from lib.agent import wait_pg

WORKER = Path(__file__).parent / "lib" / "call_once.py"

wait_pg()


def call(thread_id, text):
    t = time.perf_counter()
    p = subprocess.run([sys.executable, str(WORKER), thread_id, text],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    wall = (time.perf_counter() - t) * 1000
    line = next((l for l in p.stdout.splitlines() if l.startswith("RESULT ")), None)
    if p.returncode != 0 or line is None:
        print(f"процесс lib/call_once.py rc={p.returncode}")
        print(p.stdout)
        sys.exit(1)
    r = json.loads(line[7:])
    r["wall_ms"] = round(wall, 1)
    print(f"> [{thread_id}] {text}")
    print(f"  сообщений до={r['before']} после={r['after']} active_agent={r['active_agent']}")
    print(f"  ответ: {r['last']}")
    print(f"  холодный процесс целиком: {r['wall_ms']} мс; импорт: {r['import_ms']} мс; "
          f"подключение и setup: {r['setup_ms']} мс; invoke: {r['invoke_ms']} мс")
    return r


tid = "demo-" + uuid.uuid4().hex[:8]
r1 = call(tid, "Хочу купить тариф")
r2 = call(tid, "Нужна поддержка, у меня ошибка")
r3 = call(tid, "Спасибо")
other = call("demo-" + uuid.uuid4().hex[:8], "Привет")

ok = (r1["before"] == 0 and r2["before"] == r1["after"] and r3["before"] == r2["after"]
      and r3["active_agent"] == "support_agent" and other["before"] == 0)
print("состояние восстановлено в новом процессе по thread_id:", ok)
walls = [r["wall_ms"] for r in (r1, r2, r3, other)]
print(f"время процесса, мс: мин {min(walls)}, макс {max(walls)}")
sys.exit(0 if ok else 1)
