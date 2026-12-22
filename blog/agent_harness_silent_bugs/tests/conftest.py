# langchain==1.4.7, pytest==8.4.2: фикстура fake-модели на function scope; написано для статьи по документации unit-testing
import pytest

from harness.fakes import ToolFakeModel, final_reply, tool_call_reply


@pytest.fixture  # function scope: итератор ответов исчерпывается, на каждый тест нужен новый
def fake_model():
    return ToolFakeModel(messages=iter([tool_call_reply(), final_reply()]))
