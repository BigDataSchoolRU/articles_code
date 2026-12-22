# Пин: стенд alpine:3.25.1, версии OpenSSH и OpenSSL демо печатает сам (ssh -V). Происхождение: авторский код статьи.
import sys

from lib.common import dc, ssh, wait_ready, die

wait_ready("client")
wait_ready("sshd")

_, ver = dc("client", "ssh -V")
print("клиент:", ver.strip())

# Базовый путь: ssh -v без настроек KexAlgorithms
rc, out = ssh("", "echo login_ok")
algo = None
for line in out.splitlines():
    line = line.replace("debug1: ", "").strip()
    if "kex: algorithm:" in line:
        algo = line.split("kex: algorithm:", 1)[1].strip()
        print(line)
    elif "remote software version" in line or "kex: host key algorithm" in line:
        print(line)
    elif line == "login_ok":
        print("вход по ключу: login_ok")

if rc != 0 or algo is None:
    die(f"ошибка: вход не удался, rc={rc}\n{out[-1500:]}")
print("постквантовый обмен ключами:", "да" if ("mlkem" in algo or "sntrup" in algo) else "нет")
if not ("mlkem" in algo or "sntrup" in algo):
    sys.exit(1)
