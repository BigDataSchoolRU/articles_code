# Пин: только стандартная библиотека Python 3; langgraph==1.2.19 здесь не нужен. Происхождение: авторский код статьи, модель заменена скриптованной fake-моделью (измеряется логика цикла, не поведение LLM).
"""Голый цикл harness: вызов модели -> tool -> результат в историю -> условие остановки."""
import shutil
import sys
from pathlib import Path

SANDBOX = Path("work/bare_sandbox")


# ---- tools: оба работают только внутри песочницы ----
def _safe(root: Path, name: str) -> Path:
    p = (root / name).resolve()
    r = root.resolve()
    if p != r and r not in p.parents:
        raise ValueError(f"путь {name!r} выходит за пределы песочницы")
    return p


def read_file(root: Path, path: str) -> str:
    return _safe(root, path).read_text(encoding="utf-8")


def write_file(root: Path, path: str, content: str) -> str:
    p = _safe(root, path)
    p.write_text(content, encoding="utf-8")
    return f"записано {len(content)} симв. в {path}"


TOOLS = {"read_file": read_file, "write_file": write_file}


# ---- fake-модель: ответ определяется числом уже сделанных ответов ассистента ----
def scripted(script):
    def model(messages):
        n = sum(1 for m in messages if m["role"] == "assistant")
        if n < len(script):
            return script[n]
        last = messages[-1]["content"]
        return {"role": "assistant", "content": f"Готово. Последний результат tool: {last[:40]}"}
    return model


def call(i, name, **args):
    return {"role": "assistant", "content": "",
            "tool_calls": [{"id": f"c{i}", "name": name, "args": args}]}


# ---- сам цикл ----
def run(model, task, root, max_steps):
    messages = [{"role": "user", "content": task}]
    for step in range(1, max_steps + 1):
        reply = model(messages)                      # 1. вызов модели
        messages.append(reply)
        calls = reply.get("tool_calls") or []
        if not calls:                                # 2. нет tool call -> финальный ответ
            return messages, step, "final"
        for c in calls:                              # 3. исполняем tool, ошибки тоже идут в историю
            try:
                out = TOOLS[c["name"]](root, **c["args"])
            except Exception as e:
                out = f"ERROR: {type(e).__name__}: {e}"
            messages.append({"role": "tool", "id": c["id"], "name": c["name"], "content": out})
    return messages, max_steps, "step_limit"         # 4. лимит шагов защищает от бесконечного цикла


def show(title, messages, steps, reason):
    print(f"--- {title}: шагов модели={steps}, остановка={reason}, сообщений={len(messages)}")
    for m in messages:
        text = m["content"] or str(m.get("tool_calls"))
        print(f"  [{m['role']}] {text[:90]}")


def main():
    shutil.rmtree(SANDBOX, ignore_errors=True)
    SANDBOX.mkdir(parents=True)
    (SANDBOX / "notes.txt").write_text("harness = цикл + tools + состояние\n", encoding="utf-8")

    # Базовый путь: прочитать файл, записать результат, ответить
    m1 = scripted([
        call(1, "read_file", path="notes.txt"),
        call(2, "write_file", path="summary.txt", content="summary: цикл + tools"),
    ])
    msgs, steps, reason = run(m1, "суммаризуй notes.txt", SANDBOX, max_steps=10)
    show("базовый сценарий", msgs, steps, reason)
    assert reason == "final" and steps == 3, (steps, reason)
    assert (SANDBOX / "summary.txt").read_text(encoding="utf-8") == "summary: цикл + tools"
    print("OK: summary.txt записан, цикл завершился на шаге 3")

    # Граничный случай 1: tool пытается выйти из песочницы
    m2 = scripted([call(1, "write_file", path="../escape.txt", content="x")])
    msgs, steps, reason = run(m2, "запиши за пределы", SANDBOX, max_steps=10)
    show("выход из песочницы", msgs, steps, reason)
    assert msgs[2]["content"].startswith("ERROR: ValueError"), msgs[2]
    assert not Path("work/escape.txt").exists()
    print("OK: ошибка tool вернулась в историю, файл вне песочницы не создан")

    # Граничный случай 2: модель зациклилась, срабатывает лимит шагов
    endless = scripted([call(i, "read_file", path="notes.txt") for i in range(1, 100)])
    msgs, steps, reason = run(endless, "зациклись", SANDBOX, max_steps=4)
    show("бесконечный цикл", msgs, steps, reason)
    assert reason == "step_limit" and steps == 4
    print("OK: остановка по лимиту max_steps=4")
    return 0


if __name__ == "__main__":
    sys.exit(main())
