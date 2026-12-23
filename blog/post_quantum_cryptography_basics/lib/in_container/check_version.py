# Python из образа python:3.13.9-slim-trixie в контейнере, stdlib. Проверка версии OpenSSL и наличия PQC-алгоритмов.
out = txt(["openssl", "version"]).strip()
print(out)
m = re.search(r"OpenSSL (\d+)\.(\d+)\.(\d+)", out)
if not m:
    raise SystemExit("не удалось разобрать версию OpenSSL")
ver = tuple(int(x) for x in m.groups())
if ver < (3, 5, 0):
    raise SystemExit(f"версия {'.'.join(map(str, ver))} ниже 3.5: нет ML-KEM/ML-DSA/SLH-DSA, нужен образ с Python и OpenSSL 3.5+, например python:3.13.9-slim-trixie")
print(f"версия со стенда: {'.'.join(map(str, ver))} (в статье писать её, а не версию из release notes)")

kem = txt(["openssl", "list", "-kem-algorithms"])
sig = txt(["openssl", "list", "-signature-algorithms"])

print("--- openssl list -kem-algorithms (ML-KEM) ---")
for line in kem.splitlines():
    if "ML-KEM" in line.upper():
        print(line.strip())
print("--- openssl list -signature-algorithms (ED25519, ML-DSA, SLH-DSA-SHA2) ---")
for line in sig.splitlines():
    u = line.upper()
    if "ED25519" in u or "ML-DSA" in u or "SLH-DSA-SHA2" in u:
        print(line.strip())

missing = []
for name in ["ML-KEM-768"]:
    if name not in kem.upper():
        missing.append(name)
for name in ["ED25519", "ML-DSA-65", "SLH-DSA-SHA2-128S", "SLH-DSA-SHA2-128F"]:
    if name not in sig.upper():
        missing.append(name)
if missing:
    raise SystemExit(f"нет алгоритмов: {', '.join(missing)}")
print("все нужные алгоритмы на месте")
