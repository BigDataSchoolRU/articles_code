# langgraph==1.2.19, langgraph-checkpoint-postgres==3.3.0; один вызов агента как отдельный процесс (написано для статьи)
import time

t0 = time.perf_counter()
import json
import sys

from langgraph.checkpoint.postgres import PostgresSaver

from agent import DSN, build_graph, wait_pg

t_import = time.perf_counter() - t0

thread_id, text = sys.argv[1], sys.argv[2]

t = time.perf_counter()
wait_pg()
# Состояние живёт в Postgres, процесс его не хранит
with PostgresSaver.from_conn_string(DSN) as cp:
    cp.setup()
    graph = build_graph(cp)
    t_setup = time.perf_counter() - t
    cfg = {"configurable": {"thread_id": thread_id}}
    before = len(graph.get_state(cfg).values.get("messages", []))
    t = time.perf_counter()
    out = graph.invoke({"messages": [("user", text)]}, cfg)
    t_invoke = time.perf_counter() - t

print("RESULT " + json.dumps({
    "before": before,
    "after": len(out["messages"]),
    "active_agent": out.get("active_agent"),
    "last": out["messages"][-1].content,
    "import_ms": round(t_import * 1000, 1),
    "setup_ms": round(t_setup * 1000, 1),
    "invoke_ms": round(t_invoke * 1000, 1),
}, ensure_ascii=False))
