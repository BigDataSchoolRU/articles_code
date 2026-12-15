# pydantic==2.14.4, sqlite3 из stdlib; демо 3: лимит шагов цикла агента на подставной модели
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from agent import guardrails as g  # noqa: E402

db = g.create_demo_db("data/demo03.db")
conn = g.open_readonly(db)


# подставная "модель" отвечает финалом после двух инструментов
def good_model(history):
    if len(history) < 2:
        return {"tool": "get_order", "args": {"order_id": len(history) + 1}}
    return {"final": "заказы 1 и 2 оплачены"}


# подставная "модель" зациклилась: просит тот же инструмент бесконечно
def looping_model(history):
    return {"tool": "get_order", "args": {"order_id": 7}}


a = g.run_agent_loop(conn, good_model)
print(f"нормальный сценарий: status={a['status']} steps={a['steps']} answer={a['answer']}")
b = g.run_agent_loop(conn, looping_model)
print(f"зацикливание: status={b['status']} steps={b['steps']} MAX_STEPS={g.MAX_STEPS} tool_calls={len(b['history'])}")
conn.close()
ok = a["status"] == "done" and b["status"] == "step_limit" and len(b["history"]) == g.MAX_STEPS
sys.exit(0 if ok else 1)
