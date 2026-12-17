# kafka_consumer_offsets_internals: помощник для демо. Python stdlib, CLI брокера apache/kafka 4.3.2 через docker compose exec. Реальный брокер, не модель.
import subprocess
import sys
import time

BIN = "/opt/kafka/bin/"
BOOT = "localhost:9092"
TOPIC = "demo-topic"
GROUP = "demo"


def fail(msg):
    print(f"ошибка: {msg}")
    sys.exit(1)


def fmt_size(n):
    # Читаемые единицы с шагом 1024, наименьшая единица КБ
    v = float(n) / 1024
    for unit in ("КБ", "МБ", "ГБ"):
        if v < 1024 or unit == "ГБ":
            return f"{v:.2f} {unit}"
        v /= 1024


def dc(args, input_text=None, timeout=240):
    """Команда внутри контейнера kafka. Возвращает (rc, stdout, stderr)."""
    cmd = ["docker", "compose", "exec", "-T", "kafka"] + list(args)
    try:
        p = subprocess.run(cmd, input=input_text, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        fail("docker не найден: нужен Docker с плагином compose")
    except subprocess.TimeoutExpired:
        fail("таймаут команды: " + " ".join(args)[:300])
    return p.returncode, p.stdout, p.stderr


def kafka(tool, *args, input_text=None, timeout=240):
    return dc([BIN + tool + ".sh", *args], input_text=input_text, timeout=timeout)


def wait_ready(seconds=150):
    # Ждём, пока брокер ответит на запрос версий API
    end = time.time() + seconds
    while time.time() < end:
        try:
            rc, _, _ = kafka("kafka-broker-api-versions", "--bootstrap-server", BOOT, timeout=30)
        except SystemExit:
            rc = 1
        if rc == 0:
            return
        time.sleep(3)
    fail("брокер не стал готов за отведённое время")


def show(title, rc, out, err=""):
    print(f"$ {title}  (rc={rc})")
    if out.strip():
        print(out.rstrip())
    if rc != 0 and err.strip():
        print(err.strip()[-1500:])


def describe():
    rc, out, err = kafka("kafka-consumer-groups", "--bootstrap-server", BOOT, "--describe", "--group", GROUP)
    show(f"kafka-consumer-groups --describe --group {GROUP}", rc, out, err)
    if rc != 0:
        fail("describe не удался; сначала запустите предыдущие демо по порядку")
    rows = {}
    for line in out.splitlines():
        f = line.split()
        if len(f) >= 6 and f[0] == GROUP and f[1] == TOPIC and f[2].isdigit():
            num = lambda s: int(s) if s.lstrip("-").isdigit() else None
            rows[int(f[2])] = (num(f[3]), num(f[4]), num(f[5]))
    if not rows:
        fail("в выводе describe нет строк по партициям")
    return rows


def reset(*mode, retries=6):
    """kafka-consumer-groups --reset-offsets; возвращает {partition: new_offset}."""
    args = ["--bootstrap-server", BOOT, "--group", GROUP, "--topic", TOPIC, "--reset-offsets", *mode]
    for _ in range(retries):
        rc, out, err = kafka("kafka-consumer-groups", *args)
        if rc == 0:
            break
        time.sleep(3)  # группа ещё может считаться активной
    show("kafka-consumer-groups " + " ".join(args[2:]), rc, out, err)
    if rc != 0:
        fail("reset-offsets завершился с ошибкой")
    res = {}
    for line in out.splitlines():
        f = line.split()
        if len(f) >= 4 and f[0] == GROUP and f[1] == TOPIC and f[2].isdigit() and f[3].isdigit():
            res[int(f[2])] = int(f[3])
    return res
