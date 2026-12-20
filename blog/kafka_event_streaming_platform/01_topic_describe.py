# Kafka 4.3.2 (apache/kafka:4.3.2), confluent-kafka==2.11.1; демо написано для статьи, вывод получен на стенде compose.yaml
import sys
import re
from collections import Counter

sys.dont_write_bytecode = True
from lib.common import wait_cluster, create_topic, show, run


def main():
    # Ждём все три брокера
    wait_cluster()
    print("в кластере 3 брокера")
    # Топик: 6 партиций, replication.factor=3, min.insync.replicas=2
    create_topic("orders", 6)
    out = show("kafka-topics.sh", "--describe", "--topic", "orders")
    cfg = show("kafka-configs.sh", "--describe", "--entity-type", "topics",
               "--entity-name", "orders")

    rows = re.findall(r"Partition: (\d+)\s+Leader: (\d+)\s+Replicas: ([\d,]+)\s+Isr: ([\d,]+)", out)
    leaders = Counter(r[1] for r in rows)
    print(f"партиций: {len(rows)}; лидеры по брокерам: {dict(sorted(leaders.items()))}")
    if len(rows) != 6:
        print("ошибка: ожидалось 6 партиций")
        return 1
    for part, leader, reps, isr in rows:
        if len(reps.split(",")) != 3 or len(isr.split(",")) != 3:
            print(f"ошибка: партиция {part} реплики={reps} isr={isr}")
            return 1
    if "min.insync.replicas=2" not in cfg:
        print("ошибка: min.insync.replicas=2 не найден в конфигурации топика")
        return 1
    print("ok: у всех партиций 3 реплики и ISR из 3")
    return 0


run(main)
