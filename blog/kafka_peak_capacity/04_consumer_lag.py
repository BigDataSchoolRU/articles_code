# Kafka 4.3.2 + confluent-kafka 2.11.1, LAG группы peak-cg после всплеска, сценарий из брифа kafka_peak_capacity
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from confluent_kafka import Consumer, KafkaError, KafkaException, Producer  # noqa: E402

from lib.kafka_tools import BOOTSTRAP, TOPIC, kexec, ts, wait_ready  # noqa: E402

GROUP = "peak-cg"
assigned = {"parts": []}


def on_assign(consumer, parts):
    # фиксируем факт назначения партиций после ребаланса
    assigned["parts"] = parts
    print(f"[{ts()}] назначены партиции: {sorted(x.partition for x in parts)}", flush=True)


def safe_commit(consumer):
    """Синхронный commit. _NO_OFFSET значит: новых оффсетов с прошлого commit нет, это не ошибка."""
    try:
        consumer.commit(asynchronous=False)
        return True
    except KafkaException as e:
        err = e.args[0] if e.args else None
        if isinstance(err, KafkaError) and err.code() == KafkaError._NO_OFFSET:
            return False
        raise


def group_lag():
    rc, out = kexec("kafka-consumer-groups.sh", "--bootstrap-server", "localhost:9092",
                    "--describe", "--group", GROUP, timeout=40)
    print(out)
    total = 0
    for line in out.splitlines():
        cols = line.split()
        if len(cols) >= 6 and cols[0] == GROUP and cols[1] == TOPIC and cols[5].isdigit():
            total += int(cols[5])
    return rc, total


ok, why = wait_ready()
if not ok:
    print(f"кластер не готов: {why}")
    sys.exit(1)

c = Consumer({"bootstrap.servers": BOOTSTRAP, "group.id": GROUP,
              "auto.offset.reset": "earliest", "enable.auto.commit": False})
c.subscribe([TOPIC], on_assign=on_assign)
p = Producer({"bootstrap.servers": BOOTSTRAP, "acks": "all", "linger.ms": 20})

# 0. Ждём назначения партиций: после рестарта брокеров в 03 координатор группы может подниматься не сразу
read = 0
t_join = time.time()
while not assigned["parts"] and time.time() - t_join < 90:
    m = c.poll(1.0)
    if m is not None and not m.error():
        read += 1
if not assigned["parts"]:
    print("консьюмер не получил партиции за 90 с")
    c.close()
    sys.exit(1)
print(f"[{ts()}] группа {GROUP} собрана за {time.time() - t_join:.1f} с")

# 1. Всплеск: 20000 сообщений за пару секунд, консьюмер читает медленно (~200 msg/s)
print(f"[{ts()}] всплеск: 20000 сообщений")
for i in range(20000):
    while True:
        try:
            p.produce(TOPIC, key=str(i % 64), value=f"burst{i}")
            break
        except BufferError:
            p.poll(0.05)
    p.poll(0)
left = p.flush(60)
print(f"[{ts()}] всплеск отправлен, в очереди продюсера осталось {left}")

t0 = time.time()
while time.time() - t0 < 15:
    m = c.poll(1.0)
    if m is None or m.error():
        continue
    read += 1
    time.sleep(0.005)  # медленная обработка
committed = safe_commit(c)
print(f"[{ts()}] медленный консьюмер прочитал {read} за {time.time() - t0:.0f} с, commit={'да' if committed else 'нечего'}")
rc, lag_before = group_lag()
print(f"LAG до разбора: {lag_before}")

# 2. Разбор backlog на полной скорости
t1 = time.time()
idle = time.time()
while time.time() - idle < 8 and time.time() - t1 < 300:
    msgs = c.consume(1000, 1.0)
    good = [m for m in msgs if not m.error()]
    if good:
        read += len(good)
        idle = time.time()
        safe_commit(c)
safe_commit(c)  # финальный commit; если всё уже закоммичено, _NO_OFFSET игнорируем
c.close()
print(f"[{ts()}] backlog разобран за {max(0.0, time.time() - t1 - 8):.1f} с, всего прочитано {read}")
rc2, lag_after = group_lag()
print(f"LAG после разбора: {lag_after}")

if lag_before <= 0 or lag_after != 0 or rc2 != 0:
    print("ожидали LAG>0 до разбора и LAG=0 после")
    sys.exit(1)
