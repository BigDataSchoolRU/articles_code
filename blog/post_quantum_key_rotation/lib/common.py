# Пин: только стандартная библиотека Python; стенд alpine:3.25.1. Происхождение: общий помощник демо статьи.
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

PROJECT = "blog-post_quantum_key_rotation"
# compose.yaml читаем из каталога кода (только чтение), писать туда не нужно
COMPOSE = Path(__file__).resolve().parent.parent / "compose.yaml"

SSH_BASE = ("ssh -v -o StrictHostKeyChecking=no "
            "-o UserKnownHostsFile=/dev/null -o GlobalKnownHostsFile=/dev/null "
            "-i /keys/id_ed25519")


def fmt_size(n: int) -> str:
    """Размер в байтах и читаемых единицах (шаг 1024)."""
    if n < 1024:
        return f"{n} Б"
    if n < 1024 ** 2:
        return f"{n} Б ({n / 1024:.2f} КБ)"
    return f"{n} Б ({n / 1024 ** 2:.2f} МБ)"


def clean(text: str) -> str:
    """Убираем пути домашних каталогов и PID из текста сторонних программ."""
    text = re.sub(r"/(?:home|root)/\S*", "<путь>", text)
    text = re.sub(r"\bpid[ =:]+\d+", "", text, flags=re.I)
    return text


def die(msg: str, code: int = 1):
    print(msg)
    sys.exit(code)


def dc(service: str, cmd: str, timeout: int = 180):
    """Команда внутри контейнера через docker compose exec. Возвращает (rc, вывод)."""
    if not shutil.which("docker"):
        die("ошибка: docker не найден в PATH, стенд недоступен")
    full = ["docker", "compose", "-p", PROJECT, "-f", str(COMPOSE),
            "exec", "-T", service, "sh", "-c", cmd]
    try:
        p = subprocess.run(full, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, timeout=timeout,
                           env={**os.environ, "NO_COLOR": "1"})
    except subprocess.TimeoutExpired:
        return 124, "таймаут команды"
    return p.returncode, clean(p.stdout)


def wait_ready(service: str, timeout: int = 300):
    """Ждём, пока в контейнере поставятся пакеты и сервис поднимется (/tmp/ready)."""
    end = time.time() + timeout
    while time.time() < end:
        rc, _ = dc(service, "test -f /tmp/ready", timeout=30)
        if rc == 0:
            return
        time.sleep(3)
    die(f"ошибка: сервис {service} не стал готов за {timeout} с")


def ssh(opts: str = "", remote: str = "echo login_ok", batch: bool = True):
    """ssh с клиента на sshd, stderr склеен со stdout. batch=False: без BatchMode, как у человека в терминале."""
    mode = "yes" if batch else "no"
    return dc("client", f"{SSH_BASE} -o BatchMode={mode} {opts} tester@sshd {remote} </dev/null", timeout=60)
