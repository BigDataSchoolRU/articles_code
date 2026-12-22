# 02_reference_nginx.py: контрольный случай, nginx 1.26.3 + OpenSSL 3.5.10 в контейнере python:3.13.9-slim-trixie, 127.0.0.1:8443
import sys

from lib.stand import exec_stand, probe, wait_ready

wait_ready()

# Клиент один раз предлагает гибрид, второй раз только классическую X25519.
# Для эталонного сервера это один и тот же сервер, меняется только клиент.
ts, hybrid = probe(["--groups", "X25519MLKEM768", "--hosts", "127.0.0.1:8443"], 60)
_, classic = probe(["--groups", "X25519", "--hosts", "127.0.0.1:8443"], 60)
print(f"Замер: {ts}")
h, c = hybrid[0], classic[0]
print(f"клиент -groups X25519MLKEM768 -> группа: {h['group']}, {h['ms']} мс")
print(f"клиент -groups X25519         -> группа: {c['group']}, {c['ms']} мс")

ok = h["group"] == "X25519MLKEM768" and c["group"] == "X25519"
if ok:
    print("Контроль пройден")
    sys.exit(0)

print("Контроль не пройден: эталонный nginx ведёт себя не так, как ожидалось")
print("детали гибрид:", h.get("detail", ""))
print("детали classic:", c.get("detail", ""))
log = exec_stand("sh", "-c", "tail -n 5 /tmp/nginx_err.log 2>&1")
print("nginx_err.log:", (log.stdout or log.stderr).strip()[-600:])
sys.exit(1)
