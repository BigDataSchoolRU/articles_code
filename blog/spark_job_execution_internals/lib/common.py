# requests==2.32.5; общие помощники демо, написаны для статьи
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path

import requests

PROJECT = "blog-spark_job_execution_internals"
COMPOSE_FILE = Path(__file__).resolve().parent.parent / "compose.yaml"
HIST = "http://127.0.0.1:18080/api/v1"


def fmt_size(n):
    n = float(n)
    for unit in ("Б", "КБ", "МБ", "ГБ"):
        if n < 1024 or unit == "ГБ":
            return f"{int(n)} Б" if unit == "Б" else f"{n:.2f} {unit}"
        n /= 1024


def need_docker():
    if not shutil.which("docker"):
        sys.exit("нет docker: стенд поднять нельзя")


def dc(*args, check=True):
    need_docker()
    cmd = ["docker", "compose", "-p", PROJECT, "-f", str(COMPOSE_FILE), *args]
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if check and p.returncode != 0:
        sys.exit(f"docker compose {args[0]} rc={p.returncode}: {p.stdout[-1500:]}")
    return p


def find_apps(timeout=120):
    """Ждём, пока history server покажет оба завершённых приложения."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            apps = requests.get(HIST + "/applications", params={"status": "completed"}, timeout=5).json()
            by = {}
            for a in apps:
                by.setdefault(a["name"], a["id"])
            if "job_aqe_off" in by and "job_aqe_on" in by:
                return by
        except (requests.RequestException, ValueError):
            pass
        time.sleep(2)
    sys.exit("history server не показал оба приложения job_aqe_off и job_aqe_on за 120 с")


def hget(path, **params):
    r = requests.get(HIST + path, params=params, timeout=15)
    r.raise_for_status()
    return r.json()


def summarize(app_id):
    jobs = hget(f"/applications/{app_id}/jobs")
    stages = hget(f"/applications/{app_id}/stages")
    done = [s for s in stages if s["status"] == "COMPLETE"]
    return {
        "jobs": len(jobs),
        "stages_complete": len(done),
        "stages_skipped": len([s for s in stages if s["status"] == "SKIPPED"]),
        "tasks": sum(s["numCompleteTasks"] for s in done),
        "shuffle_read": sum(s["shuffleReadBytes"] for s in done),
        "shuffle_write": sum(s["shuffleWriteBytes"] for s in done),
        "done": done,
    }


def task_stats(app_id, stage):
    tasks = hget(
        f"/applications/{app_id}/stages/{stage['stageId']}/{stage['attemptId']}/taskList",
        length=1000,
    )
    run = [t["taskMetrics"]["executorRunTime"] for t in tasks if "taskMetrics" in t]
    empty = sum(1 for t in tasks if t.get("taskMetrics", {}).get("shuffleReadMetrics", {}).get("recordsRead", 1) == 0)
    return len(tasks), empty, (statistics.median(run) if run else 0)
