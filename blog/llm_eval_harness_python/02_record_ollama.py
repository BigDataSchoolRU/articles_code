# Python 3.12, pydantic==2.12.5, Ollama 0.40.22, модель qwen2.5:1.5b; живой прогон трёх промптов с записью ответов в replay
import os
import time
from pathlib import Path

from harness.clients import MODEL, OllamaClient, RecordingClient, ensure_model, wait_ready
from harness.evalrun import REPLAY_PATH, evaluate, load_inputs, print_summary, save_results
from harness.prompts import PROMPTS
from harness.util import human, run_main


def main():
    base = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
    # ждём сервер и подтягиваем модель (при первом запуске нужна сеть)
    print(f"Ollama версия: {wait_ready(base)}")
    size = ensure_model(base)
    print(f"модель {MODEL}: {human(size)}")
    rubric, cases = load_inputs()
    rec = RecordingClient(OllamaClient(base), REPLAY_PATH)
    for name, system in PROMPTS.items():
        t0 = time.time()
        res = evaluate(rec, cases, rubric, system)
        save_results(name, res)
        print_summary(name, res, rubric)
        print(f"  время прогона: {time.time() - t0:.1f} с")
    n = len(REPLAY_PATH.read_text(encoding="utf-8").splitlines())
    print(f"записано ответов: {n}, файл {REPLAY_PATH} ({human(REPLAY_PATH.stat().st_size)})")
    for p in sorted(Path("out").glob("results_*.json")):
        print(f"результат: {p} ({human(p.stat().st_size)})")
    return 0 if n > 0 else 1


run_main(main)
