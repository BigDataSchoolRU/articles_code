# psycopg==3.2.10; фоновые задания job_id / check_status / get_result поверх таблицы в Postgres (написано для статьи)
import subprocess
import sys
from pathlib import Path

import psycopg

# Модуль импортируется как lib.jobs из корневого демо, поэтому импорт относительный
from .agent import DSN


def _conn():
    return psycopg.connect(DSN, autocommit=True)


def init():
    with _conn() as c:
        c.execute("CREATE TABLE IF NOT EXISTS jobs (job_id text PRIMARY KEY, status text, result text)")


def start_job(job_id, topic, seconds=2):
    with _conn() as c:
        c.execute("INSERT INTO jobs VALUES (%s, 'running', NULL)", (job_id,))
    # Подагент работает в отдельном процессе, главный агент не блокируется
    worker = Path(__file__).parent / "job_worker.py"
    subprocess.Popen([sys.executable, str(worker), job_id, topic, str(seconds)])
    return job_id


def check_status(job_id):
    with _conn() as c:
        return c.execute("SELECT status FROM jobs WHERE job_id=%s", (job_id,)).fetchone()[0]


def get_result(job_id):
    with _conn() as c:
        return c.execute("SELECT result FROM jobs WHERE job_id=%s", (job_id,)).fetchone()[0]
