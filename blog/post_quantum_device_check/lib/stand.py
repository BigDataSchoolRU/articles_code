# lib/stand.py: помощник для демо, находит контейнер стенда (python:3.13.9-slim-trixie) по меткам compose и вызывает docker exec; стандартная библиотека Python, на стенде демо шли под Python 3.12.3
import json
import shutil
import subprocess
import sys
import time

SERVICE = "stand"
_cid = None


def fail(msg):
    print(f"ошибка: {msg}")
    sys.exit(1)


def _docker(*args, timeout=60):
    if shutil.which("docker") is None:
        fail("docker не найден, стенд недоступен")
    try:
        return subprocess.run(["docker", *args], capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        fail(f"таймаут команды docker {args[0]}")


def container():
    """Id запущенного контейнера сервиса stand. Ищем по меткам compose, не по пути к compose.yaml:
    раннер мог поднять стенд из другого каталога."""
    global _cid
    if _cid:
        return _cid
    r = _docker("ps", "-q", "--filter", f"label=com.docker.compose.service={SERVICE}",
                "--filter", "status=running")
    ids = r.stdout.split()
    if not ids:
        ps = _docker("ps", "-a", "--format", "{{.Names}} {{.Status}}")
        fail("контейнер стенда не запущен; docker ps -a: " + (ps.stdout.strip() or ps.stderr.strip())[:600])
    _cid = ids[0]
    return _cid


def exec_stand(*cmd, timeout=60):
    return _docker("exec", container(), *cmd, timeout=timeout)


def wait_ready(limit=300):
    # ждём маркер готовности: apt установил пакеты, nginx запущен
    end = time.time() + limit
    last = ""
    while time.time() < end:
        r = exec_stand("test", "-f", "/tmp/ready")
        if r.returncode == 0:
            return
        last = (r.stderr or r.stdout).strip()
        time.sleep(3)
    fail("контейнер стенда не стал готов за отведённое время " + last[:600])


def probe(args, timeout):
    """Запускает stand/probe.py в контейнере, возвращает (ts, список результатов)."""
    r = exec_stand("python", "/work/probe.py", *args, timeout=timeout)
    if r.returncode != 0:
        fail(f"probe.py завершился с кодом {r.returncode}: {r.stderr[-1200:]}")
    rows = [json.loads(x) for x in r.stdout.splitlines() if x.startswith("{")]
    return rows[0]["ts"], rows[1:]
