# pydantic==2.14.4, sqlite3 из stdlib; демо 1: allowlist + валидация аргументов, собственный код
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from agent import guardrails as g  # noqa: E402

# БД пишем в текущий каталог запуска
db = g.create_demo_db("data/demo01.db")
print(f"БД: data/demo01.db, {g.human_size(db.stat().st_size)}")
conn = g.open_readonly(db)

# подставные tool_call, как если бы их вернула модель
calls = [
    ("get_order", {"order_id": 42}),
    ("drop_table", {"name": "orders"}),
    ("get_order", {"order_id": 42, "sql": "DELETE FROM orders"}),
    ("get_order", {"order_id": 0}),
    ("find_customers", {"name": "x"}),
    ("get_order", {"order_id": "42; DROP TABLE orders"}),
]
ok = True
expected = [None, "unknown_tool", "invalid_arguments", "invalid_arguments", "invalid_arguments", "invalid_arguments"]
for (name, args), exp in zip(calls, expected):
    out = g.dispatch_tool(conn, name, args)
    print(f"tool_call {name} {json.dumps(args, ensure_ascii=False)}")
    print(f"  -> {out}")
    got = json.loads(out).get("error")
    if got != exp:
        ok = False
        print(f"  НЕОЖИДАННО: ждали {exp}, получили {got}")
conn.close()
print("итог:", "все вызовы отработали как ожидалось" if ok else "есть расхождения")
sys.exit(0 if ok else 1)
