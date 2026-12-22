# Пин: стенд alpine:3.25.1, версии nginx и OpenSSL печатаются ниже. Происхождение: авторский код статьи.
import sys

from lib.common import dc, wait_ready

wait_ready("web")
wait_ready("client")

_, v = dc("web", "nginx -v 2>&1")
print("web:", v.strip())
_, v = dc("client", "openssl version")
print("client:", v.strip())
_, cfg = dc("web", "grep ssl_ecdh_curve /etc/nginx/nginx.conf")
print("конфиг:", cfg.strip())


def handshake(group):
    rc, out = dc("client", f"openssl s_client -connect web:8443 -groups {group} -brief </dev/null 2>&1", timeout=60)
    got = None
    for line in out.splitlines():
        low = line.lower()
        # гибридную группу s_client называет в строке "Negotiated TLS1.3 group", классическую в "Peer Temp Key"
        if "group:" in low:
            got = line.split(":", 1)[1].strip()
        elif "peer temp key:" in low and got is None:
            got = line.split(":", 1)[1].split(",")[0].strip()
    return rc, got, out


errors = []
for group, expect in (("X25519MLKEM768", "X25519MLKEM768"), ("X25519", "X25519")):
    rc, got, out = handshake(group)
    print(f"-groups {group}: rc={rc}, согласована группа: {got}")
    if got != expect:
        errors.append(f"для {group} получено {got}")
        print(out[-600:])

# Граничный случай: клиент предлагает только группу, которой нет в ssl_ecdh_curve
rc, got, out = handshake("secp256r1")
print(f"-groups secp256r1: rc={rc}, группа: {got}", "| сервер отказал" if rc != 0 else "| сервер принял")

if errors:
    print("ошибки:", "; ".join(errors))
    sys.exit(1)
