# Помощник демо dbt_airflow_cosmos: окружение, запуск команд, замеры. Python 3.12, написан для статьи.
import json
import os
import re
import stat
import subprocess
import sys
import time
from importlib import metadata
from pathlib import Path

CWD = Path.cwd()
BIN = Path(sys.executable).parent
SHIM = CWD / "shim_bin"
TIMINGS = Path("timings.json")
DAG_DATE = "2026-12-19"

# запасной запуск через интерпретатор, если консольного скрипта нет в bin окружения
_SHIMS = {
    "airflow": "-m airflow",
    "dbt": "-c 'import sys; from dbt.cli.main import cli; sys.exit(cli())'",
}


def tool(name: str) -> str:
    """Путь к исполняемому файлу: консольный скрипт окружения или обёртка над sys.executable."""
    real = BIN / name
    if real.exists():
        return str(real)
    SHIM.mkdir(exist_ok=True)
    wrapper = SHIM / name
    wrapper.write_text(f"#!/bin/sh\nexec '{sys.executable}' {_SHIMS[name]} \"$@\"\n")
    wrapper.chmod(wrapper.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return str(wrapper)


def human(n: float) -> str:
    for unit in ("Б", "КБ", "МБ", "ГБ"):
        if n < 1024 or unit == "ГБ":
            return f"{n:.2f} {unit}" if unit != "Б" else f"{int(n)} Б"
        n /= 1024


def make_env() -> dict:
    home = CWD / "airflow_home"
    env = dict(os.environ)
    env.update({
        "AIRFLOW_HOME": str(home),
        "AIRFLOW__CORE__DAGS_FOLDER": str(CWD / "airflow_dags"),
        "AIRFLOW__CORE__LOAD_EXAMPLES": "False",
        "AIRFLOW__CORE__DAGBAG_IMPORT_TIMEOUT": "180",
        # метаданные Airflow: явная синхронная SQLite в рабочем каталоге
        "AIRFLOW__DATABASE__SQL_ALCHEMY_CONN": f"sqlite:///{home / 'airflow.db'}",
        # кеш Cosmos (dbt ls, partial parse) лежит в рабочем каталоге, а не в общем /tmp
        "AIRFLOW__COSMOS__CACHE_DIR": str(CWD / "cosmos_cache"),
        "DBT_PROJECT_DIR": str(CWD / "dbt_project"),
        "DBT_BIN": tool("dbt"),
        "DUCKDB_PATH": str(CWD / "data" / "jaffle.duckdb"),
        "COSMOS_VENV_DIR": str(CWD / "cosmos_venv"),
        "DBT_CORE_PIN": metadata.version("dbt-core"),
        "DBT_DUCKDB_PIN": metadata.version("dbt-duckdb"),
        # телеметрия Cosmos и dbt выключена
        "DO_NOT_TRACK": "1",
        "SCARF_NO_ANALYTICS": "true",
        "DBT_SEND_ANONYMOUS_USAGE_STATS": "false",
        # вывод dbt без цветовых ANSI-кодов: лог читают как текст
        "DBT_USE_COLORS": "false",
        "NO_COLOR": "1",
        "PATH": f"{BIN}{os.pathsep}{SHIM}{os.pathsep}{os.environ.get('PATH', '')}",
    })
    return env


def drop_greenlet_noise(text: str) -> str:
    """Убирает traceback MissingGreenlet от aiosqlite при сборке мусора в конце процесса.

    Это шум закрытия пула async-соединения в синхронной CLI-команде: он идёт последним
    в выводе и прячет настоящую причину падения. Число убранных блоков печатается.
    """
    lines = text.splitlines()
    out, buf, dropped = [], [], 0
    for line in lines:
        if buf:
            if line.startswith((" ", "\t")) or not line.strip():
                buf.append(line)
                continue
            if line.startswith("sqlalchemy.exc.MissingGreenlet"):
                dropped += 1
                buf = []
                continue
            out.extend(buf)
            buf = []
        if line.startswith("Traceback (most recent call last)"):
            buf = [line]
            continue
        out.append(line)
    out.extend(buf)
    if dropped:
        out.append(f"(убран шум закрытия aiosqlite, MissingGreenlet: {dropped} шт.)")
    return "\n".join(out)


def clean(text: str) -> str:
    text = drop_greenlet_noise(text)
    text = text.replace(str(CWD), ".")
    text = text.replace(str(BIN), ".venv/bin")
    out = []
    for line in text.splitlines():
        if "/home/" in line or "/root/" in line or "/usr/bin/python" in line:
            continue
        if re.search(r"\bPID\b", line, re.I):
            continue
        # дамп RuntimeTaskInstance с именем хоста стенда в вывод не идёт
        if "hostname=" in line or "compute.internal" in line:
            continue
        out.append(line)
    return "\n".join(out)


def run(cmd: list, timeout: int = 1800):
    """Возвращает (rc, очищенный вывод stdout+stderr, секунды)."""
    t0 = time.perf_counter()
    try:
        p = subprocess.run(cmd, env=make_env(), stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, timeout=timeout)
        rc, out = p.returncode, p.stdout
    except subprocess.TimeoutExpired as e:
        partial = e.stdout.decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        rc, out = 124, f"таймаут {timeout} с\n{partial}"
    except OSError as e:
        rc, out = 127, f"не удалось запустить команду: {type(e).__name__}: {e.strerror}"
    return rc, clean(out), time.perf_counter() - t0


def tail(text: str, n: int = 25) -> str:
    return "\n".join(text.splitlines()[-n:])


def airflow(*args, timeout: int = 1800):
    return run([tool("airflow"), *args], timeout)


def dbt(*args, timeout: int = 1800):
    # глобальные флаги вроде --version идут без каталога проекта
    if args and args[0].startswith("--"):
        return run([tool("dbt"), *args], timeout)
    # путь абсолютный: dbt пишет корень проекта в target/partial_parse.msgpack,
    # а dbt-duckdb читает CSV сидов по этому корню; относительный корень ломает
    # сиды, когда Airflow запускает dbt из другого рабочего каталога
    project = str(CWD / "dbt_project")
    return run([tool("dbt"), *args, "--project-dir", project,
                "--profiles-dir", project], timeout)


def task_ids(dag_id: str):
    rc, out, _ = airflow("tasks", "list", dag_id)
    ids = [l.strip() for l in out.splitlines() if re.fullmatch(r"[A-Za-z0-9_.\-]+", l.strip())]
    return rc, ids, out


def record(key: str, secs: float, tasks=None) -> None:
    data = json.loads(TIMINGS.read_text()) if TIMINGS.exists() else {}
    data[key] = {"seconds": round(secs, 1), "tasks": tasks}
    TIMINGS.write_text(json.dumps(data, ensure_ascii=False, indent=1))


def fail(msg: str) -> None:
    print(f"ошибка: {msg}")
    sys.exit(1)
