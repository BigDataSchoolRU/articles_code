# Пин: стенд alpine:3.25.1, версии OpenSSH печатает ssh -V. Происхождение: авторский код статьи.
import sys

from lib.common import dc, ssh, wait_ready

wait_ready("client")
wait_ready("sshd")
errors = []

_, ver = dc("client", "ssh -V")
print("клиент:", ver.strip())


def algo_of(out):
    for line in out.splitlines():
        if "kex: algorithm:" in line:
            return line.split("kex: algorithm:", 1)[1].strip()
    return "не найдено"


def warnings(out):
    return [l.strip() for l in out.splitlines() if "post-quantum" in l]


# 1. Классический обмен: клиент должен предупредить
rc, out = ssh("-o KexAlgorithms=curve25519-sha256")
warn = warnings(out)
print("классика: rc =", rc, "| kex:", algo_of(out))
for w in warn:
    print("  предупреждение:", w)
if rc != 0:
    errors.append(f"классический вход не удался: {out[-600:]}")
elif not warn:
    # наблюдение, а не ошибка: проверяем ещё два режима запуска, без BatchMode и с запросом терминала
    print("  предупреждения нет при BatchMode=yes")
    for label, extra in (("BatchMode=no", ""), ("BatchMode=no и -tt", "-tt")):
        rc2, out2 = ssh(f"{extra} -o KexAlgorithms=curve25519-sha256", batch=False)
        warn2 = warnings(out2)
        print(f"  {label}: rc = {rc2} | предупреждений: {len(warn2)}")
        for w in warn2:
            print("    предупреждение:", w[:160])
        if warn2:
            break
    else:
        print("  клиент на стенде предупреждение не напечатал ни в одном режиме")

# 2. Принудительный постквантовый список
rc, out = ssh("-o KexAlgorithms=mlkem768x25519-sha256,sntrup761x25519-sha512")
print("принудительно PQ: rc =", rc, "| kex:", algo_of(out),
      "| предупреждений:", len(warnings(out)))
if rc != 0 or algo_of(out).split("-")[0] not in ("mlkem768x25519", "sntrup761x25519"):
    errors.append("принудительный PQ-список не сработал")

# 3. Граничный случай: тихо отключаем предупреждение. Значение no-pq-kex есть не везде, запасное: no
for value in ("no-pq-kex", "no"):
    rc, out = ssh(f"-o KexAlgorithms=curve25519-sha256 -o WarnWeakCrypto={value}")
    left = len(warnings(out))
    print(f"WarnWeakCrypto={value}: rc =", rc, "| предупреждений:", left)
    if rc == 0:
        if left:
            errors.append("WarnWeakCrypto не убрал предупреждение")
        break
    print("  значение отвергнуто:", out.strip().splitlines()[-1][:200] if out.strip() else "")
else:
    print("  опция WarnWeakCrypto недоступна в этой версии клиента")

# 4. Что умеет клиент: ssh -Q kex и ssh -Q key
_, kex = dc("client", "ssh -Q kex")
kex = kex.split()
print("ssh -Q kex: всего", len(kex), "| PQ:", ", ".join(k for k in kex if "mlkem" in k or "sntrup" in k))
_, key = dc("client", "ssh -Q key")
key = key.split()
pq = [k for k in key if "mldsa" in k]
print("ssh -Q key: всего", len(key), "| mldsa:", ", ".join(pq) if pq else "нет в выводе")

if errors:
    print("ошибки:", "; ".join(errors))
    sys.exit(1)
