# Python из образа python:3.13.9-slim-trixie в контейнере, stdlib. Общая часть скриптов стенда, подставляется перед каждым скриптом.
import json
import os
import re
import statistics
import subprocess
import tempfile
import time


def run(args):
    """Команда, байтовый stdout; при ненулевом коде исключение с stderr."""
    r = subprocess.run(args, capture_output=True)
    if r.returncode:
        raise RuntimeError(f"{' '.join(args)} rc={r.returncode}: {r.stderr.decode(errors='replace')[:2000]}")
    return r.stdout


def txt(args):
    return run(args).decode(errors="replace")


def fmt(n):
    if n < 1024:
        return f"{n} Б"
    return f"{n} Б ({n / 1024:.2f} КБ)"


def med_ms(args, n):
    """Медиана времени n запусков процесса openssl, включая старт процесса."""
    ts = []
    for _ in range(n):
        t = time.perf_counter()
        run(args)
        ts.append((time.perf_counter() - t) * 1000)
    return statistics.median(ts)
