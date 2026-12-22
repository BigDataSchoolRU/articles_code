# Помощник для демо: запуск штатных CLI Kafka 4.3.2 (apache/kafka:4.3.2) через docker compose exec. Написан для статьи, stdlib Python 3
import re
import subprocess
import sys
import time

BOOT = "localhost:9092"
BIN = "/opt/kafka/bin/"


def die(msg):
    print(f"ошибка: {msg}")
    sys.exit(1)


def clean(text):
    # убираем пути из текста ошибок сторонних утилит
    return re.sub(r"/(home|root)/\S*", "", text)


def human(n):
    # размеры печатаем только в КБ, МБ, ГБ
    n = float(n) / 1024
    for unit in ("КБ", "МБ"):
        if n < 1024:
            return f"{n:.2f} {unit}"
        n /= 1024
    return f"{n:.2f} ГБ"


def run(args, stdin=None, timeout=300):
    cmd = ["docker", "compose", "exec", "-T", "-e", "NO_COLOR=1", "kafka"] + args
    try:
        p = subprocess.run(cmd, input=stdin, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        die("docker не найден: стенд поднять нельзя")
    except subprocess.TimeoutExpired:
        die(f"таймаут команды {args[0]}")
    return p.returncode, p.stdout, p.stderr


def wait_ready(limit=180):
    end = time.time() + limit
    last = ""
    while time.time() < end:
        try:
            rc, out, err = run([BIN + "kafka-topics.sh", "--bootstrap-server", BOOT, "--list"], timeout=60)
        except SystemExit:
            raise
        if rc == 0:
            print("брокер готов")
            return
        last = err
        time.sleep(3)
    die("брокер не стал готов за отведённое время: " + clean(last)[:1500])


def _ok(rc, out, err, what):
    if rc != 0:
        die(f"{what} rc={rc}: {clean(err or out)[:3000]}")


def create_topic(name, partitions):
    rc, out, err = run([BIN + "kafka-topics.sh", "--bootstrap-server", BOOT, "--create",
                        "--if-not-exists", "--topic", name,
                        "--partitions", str(partitions), "--replication-factor", "1"])
    _ok(rc, out, err, "create topic")
    print(out.strip())


def alter_partitions(name, partitions):
    rc, out, err = run([BIN + "kafka-topics.sh", "--bootstrap-server", BOOT, "--alter",
                        "--topic", name, "--partitions", str(partitions)])
    _ok(rc, out, err, "alter topic")


def describe(name):
    rc, out, err = run([BIN + "kafka-topics.sh", "--bootstrap-server", BOOT, "--describe", "--topic", name])
    _ok(rc, out, err, "describe topic")
    return out.strip()


def offsets(name):
    # kafka-get-offsets.sh печатает topic:partition:offset (конец лога = число записей, т.к. топик новый)
    rc, out, err = run([BIN + "kafka-get-offsets.sh", "--bootstrap-server", BOOT, "--topic", name])
    _ok(rc, out, err, "get offsets")
    res = {}
    for line in out.splitlines():
        parts = line.strip().split(":")
        if len(parts) == 3:
            res[int(parts[1])] = int(parts[2])
    return res


def produce(name, lines, keyed=False, props=()):
    cmd = [BIN + "kafka-console-producer.sh", "--bootstrap-server", BOOT, "--topic", name]
    if keyed:
        cmd += ["--property", "parse.key=true", "--property", "key.separator=:"]
    for p in props:
        cmd += ["--producer-property", p]
    data = "\n".join(lines) + "\n"
    rc, out, err = run(cmd, stdin=data)
    _ok(rc, out, err, "producer")
    return len(data.encode())


def consume(name, n):
    cmd = [BIN + "kafka-console-consumer.sh", "--bootstrap-server", BOOT, "--topic", name,
           "--from-beginning", "--max-messages", str(n), "--timeout-ms", "60000",
           "--property", "print.partition=true", "--property", "print.key=true"]
    rc, out, err = run(cmd, timeout=180)
    recs = []
    for line in out.splitlines():
        m = re.match(r"Partition:(\d+)\t([^\t]*)\t(.*)$", line)
        if m:
            recs.append((int(m.group(1)), m.group(2), m.group(3)))
    if len(recs) != n:
        die(f"прочитано {len(recs)} из {n} записей, rc={rc}: {clean(err)[:1500]}")
    return recs


def show_counts(title, counts, parts):
    print(f"--- {title}")
    vals = [counts.get(p, 0) for p in range(parts)]
    for p, v in enumerate(vals):
        print(f"  партиция {p}: {v}")
    print(f"  всего={sum(vals)} min={min(vals)} max={max(vals)} разброс={max(vals) - min(vals)}")
    return vals


def key_map(recs):
    res = {}
    for p, k, _ in recs:
        res.setdefault(k, {}).setdefault(p, 0)
        res[k][p] += 1
    return res
