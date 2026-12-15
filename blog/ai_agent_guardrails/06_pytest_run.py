# pytest==8.3.4, pydantic==2.14.4; демо 6: прогон pytest -v по agent/test_guardrails.py с замером времени
import os
import platform
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import pydantic

here = Path(__file__).resolve().parent
print(f"python3 {platform.python_version()}")
print(f"sqlite3.sqlite_version {sqlite3.sqlite_version}")
print(f"pydantic {pydantic.VERSION}")

env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
# кэш pytest отключён: снимок кода только для чтения; временные БД во tmp_path
t0 = time.perf_counter()
proc = subprocess.run(
    [sys.executable, "-m", "pytest", "-v", "-p", "no:cacheprovider", "--rootdir", str(here),
     str(here / "agent" / "test_guardrails.py")],
    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env, cwd=str(here),
)
elapsed = time.perf_counter() - t0
# убираем абсолютные пути каталога и интерпретатора из вывода
out = proc.stdout.replace(str(here) + os.sep, "").replace(str(here), ".").replace(sys.executable, "python3")
lines = [l for l in out.splitlines() if not l.startswith("platform ") and not l.startswith("rootdir:") and not l.startswith("cachedir:")]
print("\n".join(lines))
print(f"время прогона pytest на стенде: {elapsed:.2f} с (замер, не бенчмарк)")
sys.exit(proc.returncode)
