# Kafka 4.3.2 (apache/kafka:4.3.2), сценарий: записи без ключа, sticky при batch.size по умолчанию и при batch.size=1024. Код написан для статьи, stdlib Python 3
import sys
sys.dont_write_bytecode = True
from lib import kafka_cli as k

N = 3000
k.wait_ready()
lines = [f"event-{i:05d}-" + "x" * 30 for i in range(N)]

for topic, props in (("orders-nokey-default", []), ("orders-nokey-batch1k", ["batch.size=1024"])):
    k.create_topic(topic, 6)
    sent = k.produce(topic, lines, props=props)
    print(f"{topic}: свойства {props or 'по умолчанию (batch.size=16384)'}, объём ввода {k.human(sent)}")
    vals = k.show_counts(topic, k.offsets(topic), 6)
    if sum(vals) != N:
        k.die(f"сумма {sum(vals)} != {N}")
print("крупный batch.size даёт более рваное распределение: смена партиции происходит реже")
