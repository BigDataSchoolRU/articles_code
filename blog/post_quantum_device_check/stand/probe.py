# probe.py: запускается внутри контейнера (Python 3.13.9, OpenSSL 3.5.10 из Debian 13); одно рукопожатие openssl s_client на цель, без повторов и параллельности
import argparse
import json
import re
import subprocess
import time
from datetime import datetime, timezone

HYBRID = "X25519MLKEM768"
IP = re.compile(r"^[\d.]+$")
# OpenSSL 3.5 печатает гибрид строкой «Negotiated TLS1.3 group», а классическую группу строкой «Peer Temp Key»
KEM = re.compile(r"Negotiated TLS1\.3 group:\s*([A-Za-z0-9_-]+)")
TEMP = re.compile(r"(?:Peer|Server) Temp Key:\s*([^\n]+)")
ALERT = re.compile(r"alert ([a-z ]+?)(?::|$)", re.M)
NET = [("Connection refused", "порт закрыт"), ("Connection reset", "сброс соединения"), ("errno=104", "сброс соединения"),
       ("Name or service not known", "нет адреса в DNS"), ("unexpected eof", "обрыв соединения"), ("No route to host", "нет маршрута")]


def group_of(out):
    m = KEM.search(out)
    if m:
        return m.group(1)
    m = TEMP.search(out)
    if m:
        # «X25519, 253 bits» или «ECDH, prime256v1, 256 bits»
        parts = [x.strip() for x in m.group(1).split(",")]
        return parts[1] if parts[0] == "ECDH" and len(parts) > 1 else parts[0]
    return None


def probe(target, groups, timeout):
    host, _, port = target.partition(":")
    port = port or "443"
    cmd = ["openssl", "s_client", "-connect", f"{host}:{port}", "-tls1_3", "-groups", groups]
    if not IP.match(host):
        cmd += ["-servername", host]
    t0 = time.monotonic()
    try:
        p = subprocess.run(cmd, input=b"", capture_output=True, timeout=timeout)
        out = (p.stdout + p.stderr).decode(errors="replace")
    except subprocess.TimeoutExpired:
        return {"host": host, "status": "нет ответа со стенда", "group": "таймаут",
                "ms": int((time.monotonic() - t0) * 1000), "detail": ""}
    ms = int((time.monotonic() - t0) * 1000)
    detail = " | ".join(x.strip() for x in out.strip().splitlines()[-3:])[:300]
    g = group_of(out)
    if g:
        # поддержка = сервер выбрал гибрид; иначе ответил, но выбрал другую группу
        status = "поддерживает" if g == HYBRID else "не поддерживает"
        return {"host": host, "status": status, "group": g, "ms": ms, "detail": ""}
    m = ALERT.search(out)
    if m:
        # сервер ответил и отказал в рукопожатии TLS 1.3 с этими группами
        return {"host": host, "status": "не поддерживает", "group": "отказ: " + m.group(1).strip(), "ms": ms, "detail": detail}
    why = next((ru for key, ru in NET if key in out), "ошибка сети")
    return {"host": host, "status": "нет ответа со стенда", "group": why, "ms": ms, "detail": detail}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--groups", default="X25519MLKEM768:X25519")
    ap.add_argument("--timeout", type=float, default=10)
    ap.add_argument("--file")
    ap.add_argument("--hosts", nargs="*", default=[])
    a = ap.parse_args()
    targets = list(a.hosts)
    if a.file:
        with open(a.file, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    targets.append(line)
    print(json.dumps({"ts": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")}), flush=True)
    for t in targets:
        print(json.dumps(probe(t, a.groups, a.timeout), ensure_ascii=False), flush=True)


main()
