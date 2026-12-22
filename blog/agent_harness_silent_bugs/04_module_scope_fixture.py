# langchain==1.4.7, pytest==8.4.2: фикстура на module scope ломает поздние тесты; воспроизведение написано для статьи, прогон локальный
import sys
from pathlib import Path

from harness.runner import counts, run_pytest

TEST = '''
import pytest
from langchain_core.messages import AIMessage
from harness.fakes import ToolFakeModel


@pytest.fixture(scope="module")  # ошибка: итератор живёт дольше одного теста
def model():
    return ToolFakeModel(messages=iter([AIMessage(content="ответ")]))


def test_first(model):
    assert model.invoke("x").content == "ответ"


def test_second(model):
    assert model.invoke("x").content == "ответ"
'''

# Пишем в рабочую копию (текущий каталог), исходники не трогаем
d = Path("scope_demo")
d.mkdir(exist_ok=True)
(d / "test_scope.py").write_text(TEST, encoding="utf-8")

rc, out = run_pytest([str(d / "test_scope.py")])
for line in out.splitlines():
    if line.startswith(("PASSED", "FAILED")) or " passed" in line or " failed" in line:
        print(line[:1000])

passed, failed = counts(out)
if rc == 1 and passed == 1 and failed == 1:
    print("OK: второй тест упал из-за исчерпанного итератора при module scope")
    sys.exit(0)
print(f"ошибка: ожидался 1 failed, 1 passed, rc={rc}, passed={passed}, failed={failed}")
print(out[-3000:])
sys.exit(1)
