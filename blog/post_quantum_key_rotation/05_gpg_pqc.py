# Пин: стенд alpine:3.25.1, версию GnuPG печатает gpg --version. Происхождение: авторский код статьи.
import sys

from lib.common import dc, wait_ready, die

wait_ready("client")

ENV = "export GNUPGHOME=/tmp/gnupg_pq; "
USER_ID = "Test User <test@example.invalid>"

_, ver = dc("client", "gpg --version | head -n 1")
print("gpg:", ver.strip())


def gen(algo):
    # Чистая домашняя папка GnuPG на каждую попытку
    dc("client", "gpgconf --kill gpg-agent 2>/dev/null; rm -rf /tmp/gnupg_pq; mkdir -m 700 /tmp/gnupg_pq")
    return dc("client", ENV + 'gpg --batch --pinentry-mode loopback --passphrase "" '
              f'--quick-gen-key "{USER_ID}" {algo} default never 2>&1')


# Базовый путь: ключ pqc; если слово pqc не принято, пробуем явные имена алгоритма
used = None
for algo in ("pqc", "ky768_cv25519"):
    rc, out = gen(algo)
    if rc == 0:
        used = algo
        break
    print(f"алгоритм {algo} отвергнут: {out.strip()[:300]}")

if used is None:
    # Наблюдение: в этой сборке pqc нет. Показываем классический ключ, чтобы цикл шифрования всё равно проверить
    print("вывод: постквантовые ключи в этой сборке GnuPG недоступны, дальше классический ключ")
    rc, out = gen("default")
    if rc != 0:
        die(f"ошибка: ключ не создан: {out[:1000]}")
    used = "default (классический)"
print("ключ создан, алгоритм:", used)

_, lst = dc("client", ENV + "gpg --list-keys --with-subkey-fingerprint")
for line in lst.splitlines():
    if line.startswith(("pub", "sub", "uid")):
        print(" ", line)

# Шифрование и расшифровка синтетического файла
rc, out = dc("client", ENV + (
    "seq 1 50000 > /tmp/gpg_plain.txt && "
    'gpg --batch --yes --trust-model always -r "test@example.invalid" -o /tmp/gpg_plain.gpg -e /tmp/gpg_plain.txt 2>&1 && '
    'rm -f /tmp/gpg_plain.out && '
    'gpg --batch --yes --pinentry-mode loopback --passphrase "" -o /tmp/gpg_plain.out -d /tmp/gpg_plain.gpg 2>/dev/null && '
    "sha256sum /tmp/gpg_plain.txt /tmp/gpg_plain.out"))
if rc != 0:
    die(f"ошибка: цикл gpg не прошёл: {out[:1000]}")
parts = out.split()
h1, h2 = parts[-4], parts[-2]
print("sha256 исходник :", h1[:16] + "...")
print("sha256 после gpg:", h2[:16] + "...")
print("совпадают:", h1 == h2)
if h1 != h2:
    sys.exit(1)
