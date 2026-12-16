# langgraph==1.2.19; граничный случай: подграфы в одном узле и перестановка порядка вызовов, наблюдение без заранее заданного вывода (написано для статьи)
import operator
from typing import Annotated, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph


class SubState(TypedDict):
    seen: Annotated[list, operator.add]


class ParentState(TypedDict):
    order: list
    log: list


def make_sub(name, node_name):
    def step(s):
        return {"seen": [name]}
    b = StateGraph(SubState)
    b.add_node(node_name, step)
    b.add_edge(START, node_name)
    b.add_edge(node_name, END)
    # checkpointer=True: подграф хранит своё состояние между вызовами в одном thread_id
    return b.compile(checkpointer=True)


def build(unique):
    subs = {k: make_sub(k, "step") for k in ("a", "b")}
    if unique:
        # Обход из документации: каждый подагент обёрнут в свой StateGraph с уникальным именем узла
        for k in ("a", "b"):
            w = StateGraph(SubState)
            w.add_node(f"agent_{k}", subs[k])
            w.add_edge(START, f"agent_{k}")
            w.add_edge(f"agent_{k}", END)
            subs[k] = w.compile()

    def run(s):
        log = []
        for k in s["order"]:
            out = subs[k].invoke({"seen": []})
            log.append(f"{k}:{'+'.join(out['seen'])}")
        return {"log": log}

    g = StateGraph(ParentState)
    g.add_node("run", run)
    g.add_edge(START, "run")
    g.add_edge("run", END)
    return g.compile(checkpointer=MemorySaver())


def scenario(unique):
    """Возвращает 'воспроизвелась', 'не воспроизвелась' или текст ошибки библиотеки."""
    try:
        g = build(unique)
        cfg = {"configurable": {"thread_id": "ns"}}
        r1 = g.invoke({"order": ["a", "b"], "log": []}, cfg)["log"]
        r2 = g.invoke({"order": ["b", "a"], "log": []}, cfg)["log"]
    except Exception as e:  # noqa: BLE001
        # Исключение библиотеки тоже наблюдение: так LangGraph защищает от путаницы
        msg = f"{type(e).__name__}: {e}"
        print(f"  исключение LangGraph: {msg[:1500]}")
        return "библиотека отклонила сценарий исключением"
    print(f"  вызов 1, порядок a,b: {r1}")
    print(f"  вызов 2, порядок b,a: {r2}")
    # Путаница: подграф b увидел историю a или наоборот
    mixed = any(e.startswith("b:") and "a" in e.split(":")[1].split("+") for e in r2) or \
        any(e.startswith("a:") and "b" in e.split(":")[1].split("+") for e in r2)
    return "воспроизвелась" if mixed else "не воспроизвелась"


print("одинаковое имя узла в подграфах:")
m1 = scenario(False)
print("обёртки с уникальными именами узлов agent_a, agent_b:")
m2 = scenario(True)

print(f"путаница состояний при одинаковых именах: {m1}")
print(f"путаница состояний при обёртках с уникальными именами: {m2}")
