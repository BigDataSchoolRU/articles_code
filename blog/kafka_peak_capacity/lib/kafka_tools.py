# Kafka 4.3.2 + confluent-kafka 2.11.1, помощники стенда к статье kafka_peak_capacity, собственный код
import re
import subprocess
import time

BOOTSTRAP = "127.0.0.1:19092,127.0.0.1:29092,127.0.0.1:39092"
BIN = "/opt/kafka/bin"
BROKERS = ["kafka1", "kafka2", "kafka3"]
TOPIC = "peak"


def ts():
    return time.strftime("%H:%M:%S")


def sh(args, timeout=30):
    """Запуск команды, возврат (rc, вывод). Ошибки не бросаем."""
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout + p.stderr).strip()
    except subprocess.TimeoutExpired:
        return 124, f"таймаут {timeout} с: {' '.join(args[:4])}"
    except FileNotFoundError:
        return 127, f"нет команды {args[0]} (нужен docker CLI)"


def running(container):
    rc, out = sh(["docker", "inspect", "-f", "{{.State.Running}}", container], 15)
    return rc == 0 and out.strip() == "true"


def exec_host():
    """Контейнер для CLI-утилит: первый запущенный брокер."""
    for b in BROKERS:
        if running(b):
            return b
    return None


def kexec(tool, *args, timeout=30, container=None):
    c = container or exec_host()
    if c is None:
        return 1, "нет запущенных брокеров"
    return sh(["docker", "exec", c, f"{BIN}/{tool}", *args], timeout)


PART_RE = re.compile(r"Partition:\s*(\d+)\s+Leader:\s*(-?\w+)\s+Replicas:\s*([\d,]+)\s+Isr:\s*([\d,]*)")


def describe(topic=TOPIC, timeout=20):
    """kafka-topics.sh --describe; возвращает (rc, сырой вывод, список партиций)."""
    rc, out = kexec("kafka-topics.sh", "--bootstrap-server", "localhost:9092",
                    "--describe", "--topic", topic, timeout=timeout)
    parts = []
    for m in PART_RE.finditer(out):
        isr = [x for x in m.group(4).split(",") if x]
        parts.append({"p": int(m.group(1)), "leader": m.group(2),
                      "replicas": m.group(3).split(","), "isr": isr})
    return rc, out, parts


def isr_summary(parts):
    return " ".join(f"p{x['p']}:L{x['leader']}/isr={','.join(x['isr']) or '-'}" for x in parts)


def wait_ready(timeout=240):
    """Ждём, пока три брокера запущены и топики листятся."""
    t0 = time.time()
    last = ""
    while time.time() - t0 < timeout:
        if all(running(b) for b in BROKERS):
            ok = True
            for b in BROKERS:
                rc, last = kexec("kafka-broker-api-versions.sh", "--bootstrap-server",
                                 "localhost:9092", timeout=30, container=b)
                ok = ok and rc == 0
            if ok:
                return True, ""
        else:
            last = "не все контейнеры kafka1..3 запущены"
        time.sleep(3)
    return False, last[-1500:]
