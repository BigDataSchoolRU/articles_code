# 01_stand_versions.py: демо запускает Python 3.12.3 раннера, внутри контейнера python:3.13.9-slim-trixie; версии берутся из вывода стенда
import platform
import sys

from lib.stand import exec_stand, fail, wait_ready

print(f"Python (запуск демо): {platform.python_version()}")
wait_ready()


def first_lines(r, key):
    text = (r.stdout + r.stderr).splitlines()
    return [x.strip() for x in text if key in x]


r = exec_stand("python", "--version")
print("Python (контейнер):", r.stdout.strip() or r.stderr.strip())

r = exec_stand("openssl", "version")
ssl_line = r.stdout.strip()
print("openssl version:", ssl_line)

r = exec_stand("nginx", "-V")
for line in first_lines(r, "nginx version") + first_lines(r, "built with OpenSSL"):
    print("nginx -V:", line)

r = exec_stand("ssh", "-V")
print("ssh -V:", (r.stderr or r.stdout).strip())

r = exec_stand("openssl", "list", "-kem-algorithms")
kem = [x.strip() for x in r.stdout.splitlines() if "ML-KEM" in x or "MLKEM" in x]
print("KEM-алгоритмы ML-KEM в провайдере:", len(kem))

# без OpenSSL 3.5 группы X25519MLKEM768 нет, дальше идти бессмысленно
if "OpenSSL 3.5" not in ssl_line or not kem:
    fail("нужен OpenSSL 3.5 с ML-KEM")
print("OK: стенд готов")
