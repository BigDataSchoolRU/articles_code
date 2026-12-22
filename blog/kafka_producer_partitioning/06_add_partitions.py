# Kafka 4.3.2 (apache/kafka:4.3.2), сценарий: ключи до и после --alter --partitions 9. Код написан для статьи, stdlib Python 3
import sys
sys.dont_write_bytecode = True
from lib import kafka_cli as k

TOPIC = "orders-remap"
KEYS = [f"customer-{i}" for i in range(20)]
k.wait_ready()
k.create_topic(TOPIC, 6)

k.produce(TOPIC, [f"{key}:before-{j}" for key in KEYS for j in range(3)], keyed=True)
k.alter_partitions(TOPIC, 9)
print("партиций после alter:", len(k.offsets(TOPIC)))
# новый процесс продюсера подтянет свежие метаданные топика
k.produce(TOPIC, [f"{key}:after-{j}" for key in KEYS for j in range(3)], keyed=True)

recs = k.consume(TOPIC, len(KEYS) * 6)
before, after = {}, {}
for p, key, val in recs:
    (before if val.startswith("before") else after).setdefault(key, set()).add(p)

moved = 0
for key in KEYS:
    b, a = sorted(before[key]), sorted(after[key])
    flag = "" if b == a else "  <- сменил партицию"
    moved += b != a
    print(f"{key}: до {b} после {a}{flag}")
print(f"ключей сменили партицию: {moved} из {len(KEYS)}")
k.show_counts("записей по партициям после alter", k.offsets(TOPIC), 9)
