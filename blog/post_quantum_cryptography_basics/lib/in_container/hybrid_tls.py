# Python из образа python:3.13.9-slim-trixie в контейнере, stdlib + openssl 3.5 s_server/s_client. Локальные TLS 1.3 рукопожатия с разными группами.
import socket

d = tempfile.mkdtemp()
run(["openssl", "req", "-x509", "-newkey", "ed25519", "-nodes", "-keyout", d + "/k.pem",
     "-out", d + "/c.pem", "-subj", "/CN=localhost", "-days", "1"])


def port_open(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            return True
    except OSError:
        return False


def scenario(i, title, server_groups, client_groups, expect):
    port = 14433 + i
    # слушаем явно на IPv4 loopback: IPv6 в контейнере может быть выключен
    cmd = ["openssl", "s_server", "-accept", f"127.0.0.1:{port}", "-cert", d + "/c.pem", "-key", d + "/k.pem",
           "-tls1_3", "-www"]
    if server_groups:
        cmd += ["-groups", server_groups]
    srv = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            if srv.poll() is not None:
                raise RuntimeError("s_server завершился сразу")
            if port_open(port):
                break
            time.sleep(0.2)
        else:
            raise RuntimeError("s_server не открыл порт")
        ccmd = ["openssl", "s_client", "-connect", f"127.0.0.1:{port}", "-tls1_3"]
        if client_groups:
            ccmd += ["-groups", client_groups]
        r = subprocess.run(ccmd, input=b"", capture_output=True, timeout=30)
    finally:
        srv.terminate()
        try:
            srv.wait(10)
        except subprocess.TimeoutExpired:
            srv.kill()
    out = r.stdout.decode(errors="replace") + r.stderr.decode(errors="replace")
    tokens = []
    for line in out.splitlines():
        # гибрид: «Negotiated TLS1.3 group: ...»; классика: «Peer Temp Key: X25519, 253 bits»
        if "Negotiated TLS1.3 group" in line or "Temp Key" in line:
            token = line.split(":", 1)[1].split(",")[0].strip()
            # <NULL> печатается, когда группа не согласована
            if token and token != "<NULL>":
                tokens.append(token)
    print(f"[{i}] {title}")
    print(f"    сервер groups={server_groups or 'по умолчанию'}; клиент groups={client_groups or 'по умолчанию'}")
    print(f"    rc клиента={r.returncode}; группа в выводе: {tokens[0] if tokens else 'нет'}")
    if expect == "fail":
        ok = r.returncode != 0 and not tokens
        print("    ожидаемо: общей группы нет, рукопожатие не состоялось" if ok else "    НЕОЖИДАННО: рукопожатие прошло или нет ошибки")
    elif expect is None:
        ok = r.returncode == 0 and bool(tokens)
        print("    наблюдение без проверки")
    else:
        ok = r.returncode == 0 and expect in tokens
        print(f"    ожидали {expect}: {'да' if ok else 'НЕТ'}")
    if not ok:
        print("    хвост вывода s_client:")
        for line in out.strip().splitlines()[-15:]:
            print("      " + line[:300])
    return ok


results = [
    scenario(0, "гибрид с обеих сторон", "X25519MLKEM768:X25519", "X25519MLKEM768", "X25519MLKEM768"),
    scenario(1, "клиент только классический", "X25519MLKEM768:X25519", "X25519", "X25519"),
    scenario(2, "сервер только классический, клиент требует гибрид", "X25519", "X25519MLKEM768", "fail"),
    scenario(3, "настройки OpenSSL по умолчанию на обеих сторонах", None, None, None),
]
if not all(results):
    raise SystemExit("часть сценариев не дала ожидаемого результата")
print("все сценарии завершились как ожидалось")
