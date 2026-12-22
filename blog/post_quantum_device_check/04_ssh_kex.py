# 04_ssh_kex.py: OpenSSH из Debian 13 (версия по выводу ssh -V) в контейнере python:3.13.9-slim-trixie
import sys

from lib.stand import exec_stand, fail, wait_ready

wait_ready()
r = exec_stand("ssh", "-V")
print("ssh -V:", (r.stderr or r.stdout).strip())

# ssh -Q kex: все обмены ключами, которые умеет клиент
r = exec_stand("ssh", "-Q", "kex")
kex = r.stdout.split()
pq = [k for k in kex if "mlkem" in k or "sntrup" in k]
print(f"Всего kex: {len(kex)}, постквантовых: {len(pq)}")
for k in pq:
    print("  ", k)

# ssh -G печатает эффективную конфигурацию без подключения; первый в списке предпочтительнее
r = exec_stand("ssh", "-G", "example.invalid")
default = []
for line in r.stdout.splitlines():
    if line.startswith("kexalgorithms "):
        default = line.split(None, 1)[1].split(",")
print("Порядок по умолчанию, первые три:", ", ".join(default[:3]))

if not pq or not default:
    fail("постквантовые kex не найдены")
print("Первый по умолчанию постквантовый:", "да" if default[0] in pq else "нет")
sys.exit(0)
