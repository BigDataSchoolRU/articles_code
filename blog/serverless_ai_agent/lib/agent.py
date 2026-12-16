# langgraph==1.2.19, langgraph-checkpoint-postgres==3.3.0, langchain-core==1.9.5; граф по примеру handoffs из документации LangChain, модель заменена fake-моделью (написано для статьи, на стенде не подтверждено до прогона)
import time
from typing import NotRequired

from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.messages import AIMessage
from langgraph.graph import END, START, MessagesState, StateGraph

# Postgres стенда из compose.yaml, доступ без пароля, только 127.0.0.1
DSN = "postgresql://postgres@127.0.0.1:5432/postgres"


class MultiAgentState(MessagesState):
    active_agent: NotRequired[str]
    handoff: NotRequired[bool]


def wait_pg(timeout=90):
    """Ждём готовности Postgres, иначе исключение."""
    import psycopg
    end = time.time() + timeout
    last = None
    while time.time() < end:
        try:
            with psycopg.connect(DSN, connect_timeout=2):
                return
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1)
    raise RuntimeError(f"Postgres не поднялся за {timeout} с: {last}")


def make_agent(name, responses):
    # Вызов LLM: детерминированная fake-модель, качество ответов не проверяется
    model = FakeListChatModel(responses=responses)

    def node(state):
        last = state["messages"][-1].content
        reply = model.invoke(state["messages"])
        if name == "sales_agent" and "поддержк" in last.lower():
            # handoff: меняем active_agent и просим маршрутизатор передать управление
            return {
                "messages": [AIMessage(content=f"[{name}] передаю в поддержку", name=name)],
                "active_agent": "support_agent",
                "handoff": True,
            }
        return {
            "messages": [AIMessage(content=f"[{name}] {reply.content}", name=name)],
            "active_agent": name,
            "handoff": False,
        }

    return node


def route_initial(state):
    # Вход в граф: активный агент из сохранённого состояния или sales_agent
    return state.get("active_agent") or "sales_agent"


def route_after_agent(state):
    if state.get("handoff"):
        return state["active_agent"]
    return END


def build_graph(checkpointer=None):
    b = StateGraph(MultiAgentState)
    b.add_node("sales_agent", make_agent("sales_agent", ["тариф Basic или Pro", "оформляю заказ"]))
    b.add_node("support_agent", make_agent("support_agent", ["смотрю вашу ошибку", "готово"]))
    b.add_conditional_edges(START, route_initial, ["sales_agent", "support_agent"])
    b.add_conditional_edges("sales_agent", route_after_agent, ["support_agent", END])
    b.add_conditional_edges("support_agent", route_after_agent, ["sales_agent", END])
    return b.compile(checkpointer=checkpointer)
