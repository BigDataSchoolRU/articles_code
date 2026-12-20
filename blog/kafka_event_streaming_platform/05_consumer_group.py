# Kafka 4.3.2 (apache/kafka:4.3.2), confluent-kafka==2.11.1; демо написано для статьи, вывод получен на стенде compose.yaml
import sys
import threading
import time

sys.dont_write_bytecode = True
from confluent_kafka import Consumer
from lib.common import wait_cluster, create_topic, produce, show, run

TOPIC = "events"
GROUP = "g-demo"


class Member(threading.Thread):
    def __init__(self, name):
        super().__init__(daemon=True)
        self.cname = name
        self.parts = []
        self.rebalances = 0
        self.consumed = 0
        self.stop = threading.Event()

    def on_assign(self, c, parts):
        self.parts = sorted(p.partition for p in parts)
        self.rebalances += 1

    def on_revoke(self, c, parts):
        self.parts = []

    def run(self):
        c = Consumer({"bootstrap.servers": "127.0.0.1:19092,127.0.0.1:29092,127.0.0.1:39092",
                      "group.id": GROUP, "client.id": self.cname,
                      "auto.offset.reset": "earliest", "session.timeout.ms": 10000})
        c.subscribe([TOPIC], on_assign=self.on_assign, on_revoke=self.on_revoke)
        while not self.stop.is_set():
            m = c.poll(0.2)
            if m is not None and not m.error():
                self.consumed += 1
        c.close()


def wait_stable(members, hold=5, timeout=150):
    """Ждёт, пока назначение покрывает 6 партиций и не меняется hold секунд."""
    end = time.time() + timeout
    last, since = None, time.time()
    while time.time() < end:
        snap = [tuple(m.parts) for m in members]
        total = sum(len(s) for s in snap)
        if snap != last:
            last, since = snap, time.time()
        elif total == 6 and time.time() - since >= hold:
            return
        time.sleep(0.5)
    raise RuntimeError("группа не стабилизировалась")


def report(members, title):
    print(f"--- {title}")
    for m in members:
        print(f"{m.cname}: партиции {m.parts}, ребалансировок {m.rebalances}")
    active = sum(1 for m in members if m.parts)
    print(f"потребителей в группе {len(members)}, с партициями {active}")
    return active


def main():
    wait_cluster()
    create_topic(TOPIC, 6)
    res, err = produce(TOPIC, 600, tag="ev")
    print(f"подготовка: {dict(res)}")
    members = []
    try:
        for i in range(1, 4):
            m = Member(f"c{i}")
            m.start()
            members.append(m)
        wait_stable(members)
        report(members, "три потребителя на 6 партициях")
        show("kafka-consumer-groups.sh", "--describe", "--group", GROUP)

        for i in range(4, 7):
            m = Member(f"c{i}")
            m.start()
            members.append(m)
        wait_stable(members)
        a6 = report(members, "шесть потребителей: по партиции на каждого")

        for i in range(7, 9):
            m = Member(f"c{i}")
            m.start()
            members.append(m)
        wait_stable(members)
        a8 = report(members, "восемь потребителей: лишние без партиций")
        show("kafka-consumer-groups.sh", "--describe", "--group", GROUP, "--members")
    finally:
        for m in members:
            m.stop.set()
        for m in members:
            m.join(timeout=20)
    print(f"всего прочитано сообщений: {sum(m.consumed for m in members)}")
    if a6 != 6 or a8 != 6:
        print("ошибка: потолок параллелизма не равен числу партиций")
        return 1
    print("ok: параллелизм группы ограничен числом партиций (6)")
    return 0


run(main)
