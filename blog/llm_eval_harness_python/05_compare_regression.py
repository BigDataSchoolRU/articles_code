# Python 3.12, pydantic==2.12.5; сравнение baseline support_v1 и candidate support_v2_guarded по записанным ответам (replay из демо 02)
from pathlib import Path

from harness.evalrun import load_inputs, print_compare, replay_all
from harness.util import run_main


def main():
    if not Path("replay/replay.jsonl").exists():
        print("нет replay/replay.jsonl: сначала выполните 02_record_ollama.py")
        return 1
    rubric, _ = load_inputs()
    res = replay_all()
    g = print_compare("support_v1", res["support_v1"], "support_v2_guarded", res["support_v2_guarded"], rubric)
    # в CI это значение стало бы кодом возврата процесса; здесь только печатаем
    print(f"код возврата для CI был бы {g['exit_code']}")
    return 0


run_main(main)
