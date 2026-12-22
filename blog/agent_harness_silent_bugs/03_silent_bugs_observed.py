# langchain==1.4.7, langgraph==1.2.19: граничные случаи без pytest, печать наблюдаемого поведения; написано для статьи, прогон локальный
import sys

from langchain.agents import create_agent
from langchain_core.language_models.fake_chat_models import (
    FakeListChatModel,
    GenericFakeChatModel,
)
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver

from harness.fakes import ToolFakeModel, get_weather, user_input

failed = False

# 1. Исчерпание итератора GenericFakeChatModel
m = GenericFakeChatModel(messages=iter([AIMessage(content="один")]))
print("вызов 1:", m.invoke("x").content)
try:
    print("вызов 2:", m.invoke("x").content)
    failed = True
    print("ошибка: второй вызов не упал")
except Exception as e:
    print("вызов 2: исключение", type(e).__name__, str(e)[:1000])

# 2. FakeListChatModel молча повторяет список
l = FakeListChatModel(responses=["a", "b"])
got = [l.invoke("x").content for _ in range(4)]
print("FakeListChatModel, 4 вызова при 2 ответах:", got)
failed |= got != ["a", "b", "a", "b"]

# 3. bind_tools отсутствует в GenericFakeChatModel
try:
    GenericFakeChatModel(messages=iter([])).bind_tools([get_weather])
    failed = True
    print("ошибка: bind_tools не бросил исключение")
except NotImplementedError:
    print("GenericFakeChatModel.bind_tools: NotImplementedError")

# 4. thread_id: общий и разный
for t2 in ("t1", "t2"):
    replies = iter([AIMessage(content="r1"), AIMessage(content="r2")])
    agent = create_agent(ToolFakeModel(messages=replies), tools=[get_weather],
                         checkpointer=InMemorySaver())
    agent.invoke(user_input("ход 1"), {"configurable": {"thread_id": "t1"}})
    res = agent.invoke(user_input("ход 2"), {"configurable": {"thread_id": t2}})
    n = len(res["messages"])
    print(f"ход 1 на t1, ход 2 на {t2}: сообщений в состоянии {n}")
    failed |= n != (4 if t2 == "t1" else 2)

sys.exit(1 if failed else 0)
