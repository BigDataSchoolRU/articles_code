# Kafka 4.3.2 (apache/kafka:4.3.2), сценарий: тот же поток с ключами, partitioner.ignore.keys false и true. Код написан для статьи, stdlib Python 3
import sys
sys.dont_write_bytecode = True
from lib import kafka_cli as k

N = 3000
k.wait_ready()
lines = [f"customer-{i % 5}:order-{i:05d}" for i in range(N)]

for topic, props in (("orders-keys-default", []), ("orders-keys-ignore", ["partitioner.ignore.keys=true"])):
    k.create_topic(topic, 6)
    k.produce(topic, lines, keyed=True, props=props)
    print(f"{topic}: свойства {props or 'по умолчанию'}")
    k.show_counts(topic, k.offsets(topic), 6)
    km = k.key_map(k.consume(topic, N))
    for key in sorted(km):
        print(f"  {key}: партиций {len(km[key])}, раскладка {dict(sorted(km[key].items()))}")
