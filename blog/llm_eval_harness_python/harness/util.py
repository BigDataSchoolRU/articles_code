# Python 3.12; вспомогательные функции демо статьи llm_eval_harness_python, собственный код автора
import re
import sys


def human(n: int) -> str:
    """Размер в КБ/МБ/ГБ с шагом 1024."""
    x = float(n)
    for unit in ("Б", "КБ", "МБ", "ГБ"):
        if x < 1024 or unit == "ГБ":
            return f"{x:.0f} {unit}" if unit == "Б" else f"{x:.2f} {unit}"
        x /= 1024
    return f"{x:.2f} ГБ"


def scrub(text: str) -> str:
    """Убирает из текста ошибки пути файловой системы."""
    return re.sub(r"/(home|root|usr|tmp|opt|snapshot)[^\s'\"]*", "<путь>", text)


def run_main(fn) -> None:
    """Запускает демо; любое исключение превращает в строку ошибки и код 1."""
    try:
        rc = fn()
    except Exception as e:  # noqa: BLE001
        print(f"ошибка: {type(e).__name__}: {scrub(str(e))[:2000]}", flush=True)
        sys.exit(1)
    sys.exit(rc or 0)
