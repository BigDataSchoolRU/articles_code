# langgraph==1.2.19, langchain-core==1.9.5; базовый путь: handoffs между двумя агентами, fake-модель, MemorySaver (написано для статьи по схеме из документации)
import sys

from langgraph.checkpoint.memory import MemorySaver

from lib.agent import build_graph

graph = build_graph(MemorySaver())
cfg = {"configurable": {"thread_id": "t1"}}


def turn(text):
    path = []
    # stream updates показывает порядок узлов в одном вызове
    for upd in graph.stream({"messages": [("user", text)]}, cfg, stream_mode="updates"):
        path.extend(upd.keys())
    state = graph.get_state(cfg).values
    print(f"> {text}")
    print(f"  путь: {' -> '.join(path)}; active_agent={state['active_agent']}")
    print(f"  ответ: {state['messages'][-1].content}")
    return path


p1 = turn("Хочу купить тариф")
p2 = turn("Нужна поддержка, у меня ошибка")
# Третий ход: вход в граф идёт сразу в support_agent, active_agent восстановлен из состояния
p3 = turn("Спасибо")

ok = p1 == ["sales_agent"] and p2 == ["sales_agent", "support_agent"] and p3 == ["support_agent"]
print("маршрутизация как в документации:", ok)
sys.exit(0 if ok else 1)
