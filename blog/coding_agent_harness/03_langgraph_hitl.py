# Пин: langgraph==1.2.19 (requirements.txt). Происхождение: авторский код статьи; interrupt/Command и InMemorySaver из langgraph по документации. Модель скриптованная, реальный LLM не вызывается.
"""Подтверждение опасного tool: пауза на write_file, возобновление approve / edit / reject."""
import operator
import shutil
import sys
from pathlib import Path
from typing import Annotated, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

BASE = Path("work/hitl")


class State(TypedDict):
    messages: Annotated[list, operator.add]


def build(root: Path, saver):
    def safe(name):
        p = (root / name).resolve()
        if root.resolve() not in p.parents:
            raise ValueError(f"путь {name!r} вне песочницы")
        return p

    script = [{"role": "assistant", "content": "",
               "tool_calls": [{"id": "c1", "name": "write_file",
                               "args": {"path": "report.txt", "content": "черновик отчёта"}}]}]

    def model_node(state: State):
        msgs = state["messages"]
        n = sum(1 for m in msgs if m["role"] == "assistant")
        if n < len(script):
            return {"messages": [script[n]]}
        return {"messages": [{"role": "assistant", "content": f"Итог: {msgs[-1]['content']}"}]}

    def tools_node(state: State):
        # Побочный эффект (запись файла) стоит ПОСЛЕ interrupt: до решения человека файл не создаётся
        c = state["messages"][-1]["tool_calls"][0]
        args = dict(c["args"])
        decision = interrupt({"tool": c["name"], "args": args})
        action = decision["action"]
        if action == "reject":
            res = f"REJECTED: {decision.get('reason', 'без причины')}"
        else:
            if action == "edit":
                args.update(decision["args"])
            safe(args["path"]).write_text(args["content"], encoding="utf-8")
            res = f"записано {len(args['content'])} симв. в {args['path']} ({action})"
        return {"messages": [{"role": "tool", "id": c["id"], "name": c["name"], "content": res}]}

    def route(state: State):
        return "tools" if state["messages"][-1].get("tool_calls") else END

    g = StateGraph(State)
    g.add_node("model", model_node)
    g.add_node("tools", tools_node)
    g.add_edge(START, "model")
    g.add_conditional_edges("model", route, ["tools", END])
    g.add_edge("tools", "model")
    return g.compile(checkpointer=saver)


def start(graph, thread):
    cfg = {"configurable": {"thread_id": thread}}
    res = graph.invoke({"messages": [{"role": "user", "content": "запиши отчёт"}]}, cfg)
    assert "__interrupt__" in res, "ожидалась пауза"
    state = graph.get_state(cfg)
    print(f"[{thread}] пауза: next={state.next}, payload={res['__interrupt__'][0].value}")
    assert state.next == ("tools",)
    return cfg


def main():
    shutil.rmtree(BASE, ignore_errors=True)
    saver = InMemorySaver()  # один checkpointer на все треды
    roots = {}
    for t in ("approve", "edit", "reject", "nosaver"):
        roots[t] = BASE / t
        roots[t].mkdir(parents=True)

    # approve
    g = build(roots["approve"], saver)
    cfg = start(g, "approve")
    assert not (roots["approve"] / "report.txt").exists(), "файл не должен появиться до подтверждения"
    out = g.invoke(Command(resume={"action": "approve"}), cfg)
    print(f"[approve] итог: {out['messages'][-1]['content']}")
    assert (roots["approve"] / "report.txt").read_text(encoding="utf-8") == "черновик отчёта"

    # edit: возобновляем НОВЫМ экземпляром графа с тем же checkpointer (имитация рестарта процесса)
    g = build(roots["edit"], saver)
    cfg = start(g, "edit")
    g_new = build(roots["edit"], saver)
    out = g_new.invoke(Command(resume={"action": "edit", "args": {"content": "отчёт, правка человека"}}), cfg)
    print(f"[edit] итог: {out['messages'][-1]['content']}")
    assert (roots["edit"] / "report.txt").read_text(encoding="utf-8") == "отчёт, правка человека"

    # reject: tool не выполняется, причина возвращается модели
    g = build(roots["reject"], saver)
    cfg = start(g, "reject")
    out = g.invoke(Command(resume={"action": "reject", "reason": "запись запрещена политикой"}), cfg)
    print(f"[reject] итог: {out['messages'][-1]['content']}")
    assert not (roots["reject"] / "report.txt").exists()

    # Граница: без checkpointer возобновить паузу нельзя. Поведение версии наблюдаем и печатаем
    g_no = build(roots["nosaver"], None)
    try:
        res = g_no.invoke({"messages": [{"role": "user", "content": "x"}]})
    except Exception as e:
        print(f"без checkpointer исключение {type(e).__name__}: {str(e)[:150]}")
    else:
        paused = "__interrupt__" in res
        print(f"без checkpointer исключения нет, пауза в результате: {paused}")
        try:
            g_no.invoke(Command(resume={"action": "approve"}))
        except Exception as e:
            print(f"возобновление без checkpointer невозможно: {type(e).__name__}: {str(e)[:150]}")
        else:
            print("возобновление без checkpointer не вызвало исключения")
        assert not (roots["nosaver"] / "report.txt").exists(), "без подтверждения файл появиться не должен"
    print("OK: approve, edit, reject отработали")
    return 0


if __name__ == "__main__":
    sys.exit(main())
