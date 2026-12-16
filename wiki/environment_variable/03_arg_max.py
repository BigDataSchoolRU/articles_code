# Демо 3. Лимиты окружения: ARG_MAX, RLIMIT_STACK, E2BIG. Пин: Python 3.12.7 (python:3.12.7-slim). Происхождение: код по execve(2); числа это результат прогона на конкретном стенде и зависят от ядра и RLIMIT_STACK хоста, не норма.
import errno
import os
import resource
import subprocess


def human(n):
    # Читаемый размер с шагом 1024
    v = float(n)
    for unit in ("Б", "КБ", "МБ", "ГБ"):
        if v < 1024 or unit == "ГБ":
            return f"{v:.2f} {unit}" if unit != "Б" else f"{int(v)} Б"
        v /= 1024


def spawn(env):
    # Запуск /bin/true с заданным окружением; None если успех, иначе errno
    try:
        subprocess.run(["/bin/true"], env=env, check=True)
        return None
    except OSError as e:
        return e.errno


print("== 1. Лимиты стенда ==")
arg_max = os.sysconf("SC_ARG_MAX")
soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
print("ARG_MAX:", human(arg_max))
print("RLIMIT_STACK soft:", "unlimited" if soft == resource.RLIM_INFINITY else human(soft))
print("RLIMIT_STACK hard:", "unlimited" if hard == resource.RLIM_INFINITY else human(hard))

print("== 2. Одна большая переменная ==")
for kib in (64, 128, 256, 512):
    n = kib * 1024
    err = spawn({"BIG": "x" * n})
    print(f"BIG={human(n)}:", "ok" if err is None else errno.errorcode[err])

# Бинарный поиск максимальной длины значения одной переменной
lo, hi = 1, 1024 * 1024
while lo < hi:
    mid = (lo + hi + 1) // 2
    if spawn({"BIG": "x" * mid}) is None:
        lo = mid
    else:
        hi = mid - 1
print("максимальное значение одной переменной на этом стенде:", human(lo))

print("== 3. Много переменных по 64 КБ: общий лимит ==")
chunk = "x" * (64 * 1024)
env = {}
i = 0
while True:
    env[f"V{i}"] = chunk
    err = spawn(env)
    if err is not None:
        print(f"на {i + 1}-й переменной ошибка:", errno.errorcode[err], os.strerror(err))
        print("последний успешный объём окружения:", human(i * 64 * 1024))
        break
    i += 1
    if i > 200:
        print("лимит не достигнут при", human(i * 64 * 1024))
        break
