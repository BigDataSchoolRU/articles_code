# Kafka 4.3.2 (apache/kafka:4.3.2), confluent-kafka==2.11.1; демо написано для статьи, вывод получен на стенде compose.yaml
import sys
import re

sys.dont_write_bytecode = True
from lib.common import (wait_cluster, create_topic, produce, stop_broker, wait_under_replicated,
                        show, restore_all, run)


def main():
    wait_cluster()
    create_topic("orders", 6)
    try:
        # Штатный режим: acks=all, три реплики в ISR
        res, err = produce("orders", 60, tag="norm")
        print(f"штатный режим, acks=all: {dict(res)}")
        if res["OK"] != 60:
            print(f"ошибка: {err}")
            return 1

        # Останавливаем один брокер
        stop_broker(3)
        lines = wait_under_replicated("orders")
        print(f"under-replicated партиций: {len(lines)} из 6")

        # Запись при двух живых репликах (min.insync.replicas=2) должна идти
        res, err = produce("orders", 60, tag="one_down")
        print(f"один брокер остановлен, acks=all: {dict(res)}")

        out = show("kafka-topics.sh", "--describe", "--under-replicated-partitions")
        isr_sizes = {len(m.split(",")) for m in re.findall(r"Isr: ([\d,]+)", out)}
        print(f"размеры ISR в under-replicated партициях: {sorted(isr_sizes)}")
        if res["OK"] != 60 or isr_sizes != {2}:
            print(f"ошибка: запись {dict(res)} {err}; ISR {sorted(isr_sizes)}")
            return 1
        print("ok: запись продолжается при ISR=2")
    finally:
        restore_all()
    return 0


run(main)
