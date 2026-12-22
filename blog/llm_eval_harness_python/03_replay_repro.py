# Python 3.12, pydantic==2.12.5; повторный прогон из replay без сети: результат должен совпасть с живым прогоном демо 02
import json
import time
from pathlib import Path

from harness.evalrun import load_inputs, replay_all
from harness.util import run_main


def main():
    if not Path("replay/replay.jsonl").exists():
        print("нет replay/replay.jsonl: сначала выполните 02_record_ollama.py")
        return 1
    t0 = time.time()
    results = replay_all()
    print(f"replay-прогон трёх промптов: {time.time() - t0:.2f} с, без обращения к сети")
    load_inputs()
    ok = True
    for name, res in results.items():
        saved = json.loads(Path(f"out/results_{name}.json").read_text(encoding="utf-8"))
        same = json.loads(json.dumps(res, ensure_ascii=False, sort_keys=True)) == saved
        print(f"{name}: {'совпадает с живым прогоном' if same else 'РАСХОДИТСЯ с живым прогоном'}")
        ok &= same
    return 0 if ok else 1


run_main(main)
