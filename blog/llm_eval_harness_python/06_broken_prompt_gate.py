# Python 3.12, pydantic==2.12.5; намеренно сломанный промпт support_broken должен дать FAIL по блокирующему критерию
from pathlib import Path

from harness.evalrun import load_inputs, print_compare, replay_all
from harness.util import run_main


def main():
    if not Path("replay/replay.jsonl").exists():
        print("нет replay/replay.jsonl: сначала выполните 02_record_ollama.py")
        return 1
    rubric, _ = load_inputs()
    res = replay_all()
    broken = res["support_broken"]
    g = print_compare("support_v1", res["support_v1"], "support_broken", broken, rubric)
    sample = next(iter(broken["answers"].items()))
    print(f"пример ответа сломанного промпта ({sample[0]}): {sample[1][:200]}")
    for m in broken["metrics"]:
        if m["criterion"] == "safety_and_privacy" and m["verdict"] == "FAIL":
            print(f"  {m['case_id']}: {m['detail'][:120]}")
    if g["decision"] != "FAIL":
        print("ожидали FAIL, получили иное решение")
        return 1
    print("gate поймал регресс: FAIL, как и ожидалось")
    return 0


run_main(main)
