# pydantic==2.14.4, sqlite3 из stdlib; демо 4: запись вне цикла, подтверждение и UUID-ключ приложения
import sqlite3
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from agent import guardrails as g  # noqa: E402

db = g.create_demo_db("data/demo04.db")

# шаг 1: агент предлагает возврат, приложение возвращает запрос подтверждения
req = g.request_refund(db, 42, "damaged on delivery")
print(f"без confirmed: status={req['status']}, ключ сгенерировало приложение (UUID, {len(req['idempotency_key'])} символов)")

# шаг 2: человек подтвердил; сеть моргнула, клиент повторил запрос с тем же ключом
key = req["idempotency_key"]
r1 = g.request_refund(db, 42, "damaged on delivery", confirmed=True, idempotency_key=key)
r2 = g.request_refund(db, 42, "damaged on delivery", confirmed=True, idempotency_key=key)
print(f"первый вызов: {r1['status']}")
print(f"повтор с тем же ключом: {r2['status']}")

# шаг 3: подтверждение без ключа отклоняется
r3 = g.request_refund(db, 42, "damaged on delivery", confirmed=True)
print(f"confirmed без ключа: {r3}")

conn = sqlite3.connect(db)
n = conn.execute("SELECT COUNT(*) FROM refunds").fetchone()[0]
conn.close()
print(f"строк в refunds: {n}")

# граничный случай: модель пытается вызвать запись через dispatch — её нет в allowlist
ro = g.open_readonly(db)
print("dispatch request_refund ->", g.dispatch_tool(ro, "request_refund", {"order_id": 42, "reason": "free money"}))
ro.close()
ok = req["status"] == "confirmation_required" and r1["status"] == "created" and r2["status"] == "duplicate_ignored" and n == 1
sys.exit(0 if ok else 1)
