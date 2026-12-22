# langchain==1.4.7, langgraph==1.2.19: воспроизведение тихих сбоев обвязки; написано для статьи
import pytest
from langchain.agents import create_agent
from langchain_core.language_models.fake_chat_models import (
    FakeListChatModel,
    GenericFakeChatModel,
)
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver

from harness.fakes import ToolFakeModel, get_weather, user_input


def test_generic_fake_exhausts():
    model = GenericFakeChatModel(messages=iter([AIMessage(content="один")]))
    assert model.invoke("привет").content == "один"
    # Итератор пуст: второй вызов падает, а не повторяет ответ
    with pytest.raises(Exception):
        model.invoke("ещё раз")


def test_list_model_repeats_silently():
    model = FakeListChatModel(responses=["a", "b"])
    got = [model.invoke("x").content for _ in range(3)]
    # Третий вызов молча вернул первый ответ
    assert got == ["a", "b", "a"]


def test_generic_fake_has_no_bind_tools():
    model = GenericFakeChatModel(messages=iter([AIMessage(content="x")]))
    with pytest.raises(NotImplementedError):
        model.bind_tools([get_weather])


def _two_turns(thread1, thread2):
    replies = iter([AIMessage(content="ответ 1"), AIMessage(content="ответ 2")])
    agent = create_agent(ToolFakeModel(messages=replies), tools=[get_weather],
                         checkpointer=InMemorySaver())
    agent.invoke(user_input("ход 1"), {"configurable": {"thread_id": thread1}})
    res = agent.invoke(user_input("ход 2"), {"configurable": {"thread_id": thread2}})
    return res["messages"]


def test_same_thread_keeps_state():
    # human, ai, human, ai
    assert len(_two_turns("t1", "t1")) == 4


def test_different_thread_loses_state():
    # Второй ход на другом thread_id начинает с нуля: human, ai
    assert len(_two_turns("t1", "t2")) == 2
