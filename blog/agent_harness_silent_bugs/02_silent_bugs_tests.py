# langchain==1.4.7, langgraph==1.2.19, pytest==8.4.2: pytest тихих сбоев (исчерпание, повтор, bind_tools, thread_id); написано для статьи
import sys

from harness.runner import BASE, counts, run_pytest

rc, out = run_pytest([str(BASE / "tests" / "test_silent.py")])
print(out[-4000:])
passed, failed = counts(out)
if rc != 0 or passed != 5 or failed:
    print(f"ошибка: pytest rc={rc}, passed={passed}, failed={failed}, ожидалось 5 passed")
    sys.exit(1)
print("OK: тихие сбои воспроизведены, 5 passed")
