# Python 3.13, stdlib. Помощник: запуск скриптов и команд в контейнере стенда через docker compose exec; если docker недоступен, запасной путь через локальный openssl. Написан по брифу, не прогнан.
import subprocess
import sys
import time
from pathlib import Path

PROJECT = "blog-post_quantum_cryptography_basics"
SERVICE = "pq"
ROOT = Path(__file__).resolve().parent.parent
COMPOSE = ROOT / "compose.yaml"
IN_CONTAINER = ROOT / "lib" / "in_container"

# True, если docker из демо недоступен и команды идут напрямую в локальный openssl
LOCAL = False
_DOCKER_DOWN = ("cannot connect to the docker", "permission denied", "is the docker daemon running")


def clean(text: str) -> str:
    # Убираем абсолютные пути из текста ошибок
    return text.replace(str(ROOT), ".")


def fail(msg: str, rc: int = 2):
    print(f"ошибка: {clean(msg)}")
    sys.exit(rc)


def _base():
    return ["docker", "compose", "-p", PROJECT, "-f", str(COMPOSE)]


def _exec(cmd, stdin=None, timeout=600):
    global LOCAL
    if not LOCAL:
        full = _base() + ["exec", "-T", "-e", "NO_COLOR=1", SERVICE] + cmd
        try:
            r = subprocess.run(full, input=stdin, capture_output=True, text=True, timeout=timeout)
            low = (r.stderr or "").lower()
            if r.returncode != 0 and any(s in low for s in _DOCKER_DOWN):
                LOCAL = True
                print("docker недоступен из демо, используется локальный openssl")
            else:
                return r
        except FileNotFoundError:
            LOCAL = True
            print("docker не найден, используется локальный openssl")
        except subprocess.TimeoutExpired:
            fail(f"таймаут {timeout} с при выполнении {' '.join(cmd[:3])}")
    full = [sys.executable if c == "python3" and i == 0 else c for i, c in enumerate(cmd)]
    try:
        return subprocess.run(full, input=stdin, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        fail(f"не найдена команда {full[0]}: нужен Docker с плагином compose или локальный openssl 3.5+")
    except subprocess.TimeoutExpired:
        fail(f"таймаут {timeout} с при выполнении {' '.join(cmd[:3])}")


def wait_ready(timeout: int = 240) -> str:
    """Ждём, пока контейнер ответит на openssl version."""
    deadline = time.time() + timeout
    last = ""
    while time.time() < deadline:
        r = _exec(["openssl", "version"], timeout=30)
        if r.returncode == 0:
            return r.stdout.strip()
        last = (r.stderr or r.stdout)[:1000]
        time.sleep(3)
    fail(f"контейнер pq не готов за {timeout} с: {last}")


def run_script(name: str, *args: str) -> str:
    """Отправляет lib/in_container/<name> в python3 контейнера через stdin, печатает вывод."""
    code = (IN_CONTAINER / "_common.py").read_text() + "\n" + (IN_CONTAINER / name).read_text()
    r = _exec(["python3", "-", *args], stdin=code)
    if r.stdout:
        print(clean(r.stdout), end="" if r.stdout.endswith("\n") else "\n")
    if r.returncode != 0:
        err = clean(r.stderr or "")
        print(f"ошибка в контейнере (rc={r.returncode}): {err[-2000:]}")
        sys.exit(r.returncode or 1)
    return r.stdout
