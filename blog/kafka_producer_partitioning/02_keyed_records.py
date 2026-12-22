# Kafka 4.3.2 (apache/kafka:4.3.2), сценарий: 30 записей с 5 ключами, ключ всегда в одной партиции. Код написан для статьи, stdlib Python 3
import sys
sys.dont_write_bytecode = True
from lib import kafka_cli as k

TOPIC = "orders-keyed"
k.wait_ready()
k.create_topic(TOPIC, 6)
keys = [f"customer-{i}" for i in range(5)]
# формат key:value, разделитель задан в key.separator
lines = [f"{keys[i % 5]}:order-{i:03d}" for i in range(30)]
sent = k.produce(TOPIC, lines, keyed=True)
print("отправлено записей: 30, объём ввода:", k.human(sent))

recs = k.consume(TOPIC, 30)
km = k.key_map(recs)
bad = 0
for key in sorted(km):
    print(f"{key}: партиции {km[key]}")
    if len(km[key]) != 1:
        bad += 1
k.show_counts("записей по партициям", k.offsets(TOPIC), 6)
if bad:
    k.die(f"ключей в нескольких партициях: {bad}")
print("каждый ключ лежит ровно в одной партиции")
