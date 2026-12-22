# langchain==1.4.7, langgraph==1.2.19: fake-модель и инструмент для демо; код написан для статьи по странице unit-testing документации LangChain
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from langchain_core.tools import tool


class ToolFakeModel(GenericFakeChatModel):
    """GenericFakeChatModel без bind_tools: create_agent с tools падает.
    Подкласс возвращает self, ответы остаются заранее заданными."""

    def bind_tools(self, tools, **kwargs):
        return self


@tool
def get_weather(city: str) -> str:
    """Вернуть погоду в городе."""
    return f"В городе {city} +5, облачно"


def tool_call_reply(city: str = "Москва") -> AIMessage:
    # Первый ответ модели: просьба вызвать инструмент
    return AIMessage(
        content="",
        tool_calls=[{"name": "get_weather", "args": {"city": city}, "id": "call_1"}],
    )


def final_reply(text: str = "В Москве +5, облачно") -> AIMessage:
    # Второй ответ модели: финальный текст после результата инструмента
    return AIMessage(content=text)


def user_input(text: str) -> dict:
    return {"messages": [{"role": "user", "content": text}]}
