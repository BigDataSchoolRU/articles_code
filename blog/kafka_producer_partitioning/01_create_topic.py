# Kafka 4.3.2 (apache/kafka:4.3.2), сценарий: создать топик с 6 партициями. Код написан для статьи, stdlib Python 3
import sys
sys.dont_write_bytecode = True
from lib import kafka_cli as k

k.wait_ready()
# топик на 6 партиций, replication-factor 1 (один брокер)
k.create_topic("orders-events", 6)
print(k.describe("orders-events"))
off = k.offsets("orders-events")
if len(off) != 6:
    k.die(f"ожидали 6 партиций, получили {len(off)}")
print("партиций:", len(off), "- шаг прошёл")
