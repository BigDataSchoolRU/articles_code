# Общие функции демо: Kafka 4.3.2 (apache/kafka:4.3.2), confluent-kafka==2.11.1; написано для статьи, без внешних источников
import re
import shutil
import subprocess
import sys
import time
from collections import Counter

from confluent_kafka import Consumer, Producer, TopicPartition, OFFSET_BEGINNING
from confluent_kafka.admin import AdminClient

# Внешние listener-ы брокеров на 127.0.0.1 (для Python-клиента с хоста)
BOOT = "127.0.0.1:19092,127.0.0.1:29092,127.0.0.1:39092"
# Внутренние адреса (для CLI внутри контейнеров)
INT_BOOT = "kafka1:9092,kafka2:9092,kafka3:9092"
BIN = "/opt/kafka/bin/"


def clean(text):
    """Убирает из текста пути домашних каталогов, интерпретатора и PID."""
    text = re.sub(r"/(?:home|root)/\S*", "", text)
    text = re.sub(r"/usr/(?:local/)?bin/python\S*", "", text)
    text = re.sub(r"\bPID[ =:]*\d+", "", text)
    return text


def fmt_size(n):
    """Читаемый размер с шагом 1024."""
    if n < 1024:
        return f"{n} Б"
    v = float(n)
    for unit in ("КБ", "МБ", "ГБ"):
        v /= 1024
        if v < 1024 or unit == "ГБ":
            return f"{v:.2f} {unit}"


def sh(args, timeout=180, check=True):
    if shutil.which("docker") is None:
        raise SystemExit("docker не найден в PATH: стенд без него не поднять")
    r = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, timeout=timeout)
    if check and r.returncode != 0:
        raise RuntimeError(f"{' '.join(args[:4])} rc={r.returncode}: {clean(r.stdout)[-1500:]}")
    return r.stdout


def alive_node():
    for i in (1, 2, 3):
        o = sh(["docker", "inspect", "-f", "{{.State.Running}} {{.State.Paused}}", f"kafka{i}"],
               check=False).strip()
        if o == "true false":
            return f"kafka{i}"
    raise RuntimeError("ни один брокер не запущен")


def cli(tool, *args, node=None, timeout=180):
    """Запуск штатного CLI из образа через docker exec; строки лога log4j убираются."""
    node = node or alive_node()
    out = sh(["docker", "exec", node, BIN + tool, "--bootstrap-server", INT_BOOT, *args],
             timeout=timeout)
    keep = [l for l in out.splitlines()
            if not re.match(r"^\[\d{4}-\d\d-\d\d", l) and not l.startswith("WARN")]
    return clean("\n".join(keep)).strip("\n")


def show(tool, *args):
    print(f"$ {tool} {' '.join(args)}")
    out = cli(tool, *args)
    print(out if out else "(пустой вывод)")
    return out


def wait_cluster(n=3, timeout=300):
    """Ждёт, пока с хоста видны все n брокеров."""
    admin = AdminClient({"bootstrap.servers": BOOT})
    end = time.time() + timeout
    while time.time() < end:
        try:
            md = admin.list_topics(timeout=5)
            if len(md.brokers) == n:
                return
        except Exception:
            pass
        time.sleep(3)
    raise RuntimeError(f"кластер не набрал {n} брокеров за {timeout} с")


def create_topic(name, partitions, min_isr=2):
    out = cli("kafka-topics.sh", "--create", "--if-not-exists", "--topic", name,
              "--partitions", str(partitions), "--replication-factor", "3",
              "--config", f"min.insync.replicas={min_isr}")
    print(out if out else f"топик {name} уже есть")


def under_replicated(topic=None):
    args = ["--describe", "--under-replicated-partitions"]
    if topic:
        args += ["--topic", topic]
    out = cli("kafka-topics.sh", *args)
    return [l.strip() for l in out.splitlines() if "Partition:" in l]


def wait_under_replicated(topic=None, timeout=120):
    end = time.time() + timeout
    while time.time() < end:
        try:
            lines = under_replicated(topic)
            if lines:
                return lines
        except Exception:
            pass
        time.sleep(3)
    raise RuntimeError("under-replicated партиции не появились")


def wait_isr_full(timeout=300):
    end = time.time() + timeout
    while time.time() < end:
        try:
            if not under_replicated():
                return
        except Exception:
            pass
        time.sleep(3)
    raise RuntimeError("ISR не восстановился за отведённое время")


def stop_broker(i):
    sh(["docker", "stop", "-t", "30", f"kafka{i}"])
    print(f"остановлен kafka{i}")


def restore_all():
    """Возвращает все брокеры и ждёт полного ISR."""
    t0 = time.time()
    for i in (1, 2, 3):
        sh(["docker", "unpause", f"kafka{i}"], check=False)
        sh(["docker", "start", f"kafka{i}"], check=False)
    wait_cluster()
    wait_isr_full()
    print(f"брокеры возвращены, under-replicated нет, {time.time() - t0:.0f} с")


def leader_of(topic, partition=0):
    md = AdminClient({"bootstrap.servers": BOOT}).list_topics(topic, timeout=15)
    return md.topics[topic].partitions[partition].leader


def produce(topic, n, conf=None, partitions=None, timeout=60, pause=0.0, tag="m"):
    """Шлёт n сообщений, возвращает (Counter результатов, текст первой ошибки)."""
    cfg = {"bootstrap.servers": BOOT, "acks": "all"}
    cfg.update(conf or {})
    p = Producer(cfg)
    res = Counter()
    first = []

    def cb(err, msg):
        if err:
            res[err.name()] += 1
            if not first:
                first.append(str(err))
        else:
            res["OK"] += 1

    for i in range(n):
        kw = {}
        if partitions:
            kw["partition"] = partitions[i % len(partitions)]
        while True:
            try:
                p.produce(topic, value=f"{tag}-{i}".encode(), on_delivery=cb, **kw)
                break
            except BufferError:
                p.poll(0.2)
        p.poll(0)
        if pause:
            time.sleep(pause)
    left = p.flush(timeout)
    if left:
        res["NOT_DELIVERED"] += left
    return res, (first[0] if first else "")


def read_all(topic, timeout=90):
    """Читает топик с начала до конечных офсетов, возвращает список значений."""
    c = Consumer({"bootstrap.servers": BOOT, "group.id": "reader-" + topic,
                  "enable.auto.commit": "false", "auto.offset.reset": "earliest"})
    md = c.list_topics(topic, timeout=15)
    parts = list(md.topics[topic].partitions)
    need = 0
    for p in parts:
        lo, hi = c.get_watermark_offsets(TopicPartition(topic, p), timeout=15)
        need += hi - lo
    c.assign([TopicPartition(topic, p, OFFSET_BEGINNING) for p in parts])
    vals = []
    end = time.time() + timeout
    while len(vals) < need and time.time() < end:
        m = c.poll(0.5)
        if m is not None and not m.error():
            vals.append(m.value().decode())
    c.close()
    return vals


def run(main):
    """Единая точка выхода демо: ненулевой код при ошибке, без трейсбэка с путями."""
    try:
        rc = main()
    except SystemExit:
        raise
    except Exception as e:
        print(f"ошибка: {type(e).__name__}: {clean(str(e))}")
        rc = 1
    sys.exit(rc)
