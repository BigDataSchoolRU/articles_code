# langchain==1.4.7, langgraph==1.2.19: тест tool-calling цикла на fake-модели; написано для статьи
from langchain.agents import create_agent
from langchain_core.messages import AIMessage, ToolMessage

from harness.fakes import get_weather, user_input


def test_tool_loop(fake_model):
    agent = create_agent(fake_model, tools=[get_weather])
    result = agent.invoke(user_input("Какая погода в Москве?"))
    msgs = result["messages"]

    # Ровно один AIMessage с tool_calls и нужное имя инструмента
    tool_call_messages = [m for m in msgs if isinstance(m, AIMessage) and m.tool_calls]
    assert len(tool_call_messages) == 1
    assert tool_call_messages[0].tool_calls[0]["name"] == "get_weather"

    # Инструмент действительно выполнился
    tool_messages = [m for m in msgs if isinstance(m, ToolMessage)]
    assert len(tool_messages) == 1
    assert "+5" in tool_messages[0].content

    # Последнее сообщение - финальный ответ модели
    assert msgs[-1].content == "В Москве +5, облачно"


def test_fixture_is_fresh_per_test(fake_model):
    # Второй тест получает новую фикстуру: цикл снова проходит полностью
    agent = create_agent(fake_model, tools=[get_weather])
    result = agent.invoke(user_input("Погода?"))
    assert result["messages"][-1].content == "В Москве +5, облачно"
