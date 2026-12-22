# Kafka 4.3.2 (apache/kafka:4.3.2), сценарий: sticky по умолчанию против RoundRobinPartitioner без ключа. Код написан для статьи, stdlib Python 3
import sys
sys.dont_write_bytecode = True
from lib import kafka_cli as k

N = 3000
RR = "partitioner.class=org.apache.kafka.clients.producer.RoundRobinPartitioner"
k.wait_ready()
lines = [f"event-{i:05d}-" + "x" * 30 for i in range(N)]

spreads = {}
for topic, props in (("orders-sticky-ref", []), ("orders-roundrobin", [RR])):
    k.create_topic(topic, 6)
    k.produce(topic, lines, props=props)
    vals = k.show_counts(topic, k.offsets(topic), 6)
    if sum(vals) != N:
        k.die(f"сумма {sum(vals)} != {N}")
    spreads[topic] = max(vals) - min(vals)
print("разброс max-min:", spreads)
