# duckdb==2.0.0 polars==2.1.0 pyarrow==21.0.0; написано для статьи: общие помощники замера
import os
import re
import sys
import json
import time
import statistics
from pathlib import Path

# Выравниваем потоки ДО импорта polars: POLARS_MAX_THREADS читается при старте пула
THREADS = int(os.environ.get("BENCH_THREADS") or min(4, os.cpu_count() or 1))
os.environ["POLARS_MAX_THREADS"] = str(THREADS)

import duckdb  # noqa: E402
import polars as pl  # noqa: E402

RUNS = 5
DATA = Path("data")
RESULTS = Path("results")


def clean(text: str) -> str:
    """Убираем из текста ошибок домашние каталоги, путь интерпретатора и PID."""
    text = re.sub(r"/(home|root|Users)/[^\s'\"]*", "<path>", text)
    text = re.sub(r"/usr/(local/)?bin/python[0-9.]*", "<python>", text)
    text = re.sub(r"\bPID[:= ]*\d+", "PID <n>", text, flags=re.I)
    return text


def require_data(*names):
    for n in names:
        p = DATA / n
        if not p.exists():
            print(f"нет файла {p}: сначала запустите 01_generate_data.py")
            sys.exit(2)


def duck_connect(**settings):
    con = duckdb.connect()
    con.execute(f"SET threads={THREADS}")
    for k, v in settings.items():
        con.execute(f"SET {k}='{v}'")
    return con


def to_arrow(rel_or_cur):
    """Совместимость API выгрузки в Arrow между версиями DuckDB."""
    for name in ("to_arrow_table", "fetch_arrow_table", "arrow"):
        fn = getattr(rel_or_cur, name, None)
        if fn is None:
            continue
        res = fn()
        if hasattr(res, "read_all"):
            res = res.read_all()
        return res
    raise RuntimeError("не найден метод выгрузки DuckDB в Arrow")


def bench(fn, runs=RUNS):
    """Один прогревочный запуск отбрасываем, затем медиана из runs замеров."""
    result = fn()
    times = []
    for _ in range(runs):
        t0 = time.perf_counter()
        result = fn()
        times.append(time.perf_counter() - t0)
    return statistics.median(times), times, result


def duck_explain_analyze(con, sql):
    rows = con.execute("EXPLAIN ANALYZE " + sql).fetchall()
    return "\n".join(str(r[-1]) for r in rows)


def fmt_times(times):
    return ", ".join(f"{t:.3f}" for t in times)


def report(name, duck_med, duck_times, pl_med, pl_times, duck_plan, pl_plan, extra=None):
    ratio = max(duck_med, pl_med) / max(min(duck_med, pl_med), 1e-9)
    faster = "DuckDB" if duck_med < pl_med else "Polars"
    print(f"DuckDB медиана {duck_med:.3f} s  запуски [{fmt_times(duck_times)}]")
    print(f"Polars медиана {pl_med:.3f} s  запуски [{fmt_times(pl_times)}]")
    print(f"быстрее: {faster}, разрыв x{ratio:.2f}, потоков {THREADS}")
    RESULTS.mkdir(exist_ok=True)
    out = RESULTS / f"{name}.json"
    out.write_text(json.dumps({
        "scenario": name, "threads": THREADS,
        "duckdb_median_s": duck_med, "polars_median_s": pl_med,
        "duckdb_runs": duck_times, "polars_runs": pl_times,
        "ratio": ratio, "faster": faster,
        "duckdb_plan": duck_plan, "polars_plan": pl_plan,
        "extra": extra or {},
    }, ensure_ascii=False, indent=1))
    print(f"результат записан: {out.as_posix()}")


def check_close(label, a, b, rel=1e-6):
    a, b = float(a), float(b)
    ok = abs(a - b) <= rel * max(abs(a), abs(b), 1.0)
    print(f"сверка {label}: DuckDB={a:.4f} Polars={b:.4f} -> {'совпадает' if ok else 'РАСХОЖДЕНИЕ'}")
    if not ok:
        sys.exit(3)


def main_guard(fn):
    try:
        fn()
    except SystemExit:
        raise
    except Exception as e:  # печатаем ошибку целиком, без локальных путей
        print("ошибка: " + clean(f"{type(e).__name__}: {e}"))
        sys.exit(1)
