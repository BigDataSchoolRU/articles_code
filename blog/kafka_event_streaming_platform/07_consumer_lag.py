# Kafka 4.3.2 (apache/kafka:4.3.2), confluent-kafka==2.11.1; демо написано для статьи, вывод получен на стенде compose.yaml
import sys
import time

sys.dont_write_bytecode = True
from confluent_kafka import Consumer
from lib.common import BOOT, wait_cluster, create_topic, produce, show, fmt_size, run

TOPIC = "lagdemo"
GROUP = "g-lag"


def drain(expect, timeout=120):
    """Читает expect сообщений группой GROUP, фиксирует офсеты и выходит из группы."""
    c = Consumer({"bootstrap.servers": BOOT, "group.id": GROUP,
                  "auto.offset.reset": "earliest", "enable.auto.commit": "false"})
    c.subscribe([TOPIC])
    got = 0
    end = time.time() + timeout
    while got < expect and time.time() < end:
        m = c.poll(0.5)
        if m is not None and not m.error():
            got += 1
    c.commit(asynchronous=False)
    c.close()
    return got


def total_lag(out):
    total = 0
    for line in out.splitlines():
        f = line.split()
        if len(f) >= 6 and f[0] == GROUP and f[2].isdigit() and f[5].isdigit():
            total += int(f[5])
    return total


def main():
    wait_cluster()
    create_topic(TOPIC, 6)
    res, _ = produce(TOPIC, 120, tag="base")
    got = drain(120)
    print(f"подготовка: отправлено {dict(res)}, группа прочитала {got}")

    # Потребителей нет, продюсер пишет дальше
    payload = "x" * 180
    n = 3000
    res, _ = produce(TOPIC, n, tag="load-" + payload)
    print(f"нагрузка без потребителей: {dict(res)}, примерно {fmt_size(n * (len(payload) + 12))} полезных данных")
    time.sleep(2)
    out = show("kafka-consumer-groups.sh", "--describe", "--group", GROUP)
    lag = total_lag(out)
    print(f"суммарный LAG: {lag}")

    got = drain(n)
    print(f"потребитель вернулся и прочитал {got}")
    time.sleep(2)
    out2 = show("kafka-consumer-groups.sh", "--describe", "--group", GROUP)
    lag2 = total_lag(out2)
    print(f"суммарный LAG после чтения: {lag2}")
    if lag != n or lag2 != 0:
        print(f"ошибка: ожидался LAG {n} и затем 0")
        return 1
    print("ok: отставание выросло до числа записанных сообщений и вернулось к нулю")
    return 0


run(main)
