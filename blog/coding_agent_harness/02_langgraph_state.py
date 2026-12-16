# Пин: langgraph==1.2.19 (requirements.txt). Происхождение: авторский код статьи; API по документации LangGraph (StateGraph, add_node, add_conditional_edges, compile, invoke). Модель скриптованная.
"""Тот же цикл на StateGraph: состояние в reducer, роутер, InMemorySaver, recursion_limit."""
import operator
import shutil
import sys
from pathlib import Path
from typing import Annotated, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.errors import GraphRecursionError
from langgraph.graph import END, START, StateGraph

SANDBOX = Path("work/graph_sandbox")


class State(TypedDict):
    # operator.add: узлы возвращают только новые сообщения, история дописывается
    messages: Annotated[list, operator.add]


def _safe(name: str) -> Path:
    p = (SANDBOX / name).resolve()
    r = SANDBOX.resolve()
    if p != r and r not in p.parents:
        raise ValueError(f"путь {name!r} выходит за пределы песочницы")
    return p


def read_file(path: str) -> str:
    return _safe(path).read_text(encoding="utf-8")


def write_file(path: str, content: str) -> str:
    _safe(path).write_text(content, encoding="utf-8")
    return f"записано {len(content)} симв. в {path}"


TOOLS = {"read_file": read_file, "write_file": write_file}


def call(i, name, **args):
    return {"role": "assistant", "content": "",
            "tool_calls": [{"id": f"c{i}", "name": name, "args": args}]}


def make_model(script):
    def model_node(state: State):
        msgs = state["messages"]
        n = sum(1 for m in msgs if m["role"] == "assistant")
        if n < len(script):
            return {"messages": [script[n]]}
        return {"messages": [{"role": "assistant",
                              "content": f"Готово. Последний результат tool: {msgs[-1]['content'][:40]}"}]}
    return model_node


def tools_node(state: State):
    out = []
    for c in state["messages"][-1]["tool_calls"]:
        try:
            res = TOOLS[c["name"]](**c["args"])
        except Exception as e:
            res = f"ERROR: {type(e).__name__}: {e}"
        out.append({"role": "tool", "id": c["id"], "name": c["name"], "content": res})
    return {"messages": out}


def route(state: State):
    # условие остановки: в последнем ответе модели нет tool call
    return "tools" if state["messages"][-1].get("tool_calls") else END


def build(script, saver):
    g = StateGraph(State)
    g.add_node("model", make_model(script))
    g.add_node("tools", tools_node)
    g.add_edge(START, "model")
    g.add_conditional_edges("model", route, ["tools", END])
    g.add_edge("tools", "model")
    return g.compile(checkpointer=saver)


def main():
    shutil.rmtree(SANDBOX, ignore_errors=True)
    SANDBOX.mkdir(parents=True)
    (SANDBOX / "notes.txt").write_text("harness = цикл + tools + состояние\n", encoding="utf-8")

    script = [
        call(1, "read_file", path="notes.txt"),
        call(2, "write_file", path="summary.txt", content="summary: цикл + tools"),
    ]
    graph = build(script, InMemorySaver())
    cfg = {"configurable": {"thread_id": "t1"}}
    result = graph.invoke({"messages": [{"role": "user", "content": "суммаризуй notes.txt"}]}, cfg)

    print("--- трассировка StateGraph")
    for m in result["messages"]:
        print(f"  [{m['role']}] {(m['content'] or str(m.get('tool_calls')))[:90]}")
    n_model = sum(1 for m in result["messages"] if m["role"] == "assistant")
    print(f"шагов модели={n_model}, сообщений={len(result['messages'])}")
    assert n_model == 3 and len(result["messages"]) == 6
    assert (SANDBOX / "summary.txt").exists()

    # Чекпоинтер хранит историю по thread_id
    snap = graph.get_state(cfg)
    history = list(graph.get_state_history(cfg))
    print(f"чекпоинтов в треде t1: {len(history)}, следующий узел: {snap.next}")
    assert snap.next == () and len(snap.values["messages"]) == 6
    assert len(history) > 3

    # Граничный случай: зацикленная модель, лимит задаёт recursion_limit
    endless = [call(i, "read_file", path="notes.txt") for i in range(1, 100)]
    g2 = build(endless, InMemorySaver())
    try:
        g2.invoke({"messages": [{"role": "user", "content": "зациклись"}]},
                  {"configurable": {"thread_id": "t2"}, "recursion_limit": 6})
    except GraphRecursionError as e:
        print(f"OK: GraphRecursionError при recursion_limit=6: {str(e)[:120]}")
        snap2 = g2.get_state({"configurable": {"thread_id": "t2"}})
        print(f"сообщений в состоянии на момент остановки: {len(snap2.values['messages'])}")
        return 0
    print("ОШИБКА: лимит рекурсии не сработал")
    return 1


if __name__ == "__main__":
    sys.exit(main())
