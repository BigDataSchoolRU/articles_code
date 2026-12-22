# langchain==1.4.7, pytest==8.4.2: базовый путь, pytest tool-calling цикла на fake-модели; написано для статьи, прогон локальный
import sys

from harness.runner import BASE, counts, run_pytest

# Запускаем тесты из tests/ (там conftest.py с фикстурой function scope)
rc, out = run_pytest([str(BASE / "tests" / "test_tool_loop.py")])
print(out[-4000:])
passed, failed = counts(out)
if rc != 0 or passed != 2 or failed:
    print(f"ошибка: pytest rc={rc}, passed={passed}, failed={failed}, ожидалось 2 passed")
    sys.exit(1)
print("OK: tool-calling цикл проверен, 2 passed")
