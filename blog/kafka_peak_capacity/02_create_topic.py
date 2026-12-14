# Kafka 4.3.2 (apache/kafka:4.3.2), создание топика peak RF=3 min.insync.replicas=2, сценарий из брифа kafka_peak_capacity
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from lib.kafka_tools import TOPIC, describe, isr_summary, kexec, ts, wait_ready  # noqa: E402

# 1. Ждём кластер
ok, why = wait_ready()
if not ok:
    print(f"кластер не готов: {why}")
    sys.exit(1)
print(f"[{ts()}] три брокера отвечают")

# 2. Создаём топик; min.insync.replicas ровно 2 и не поднимаем
rc, out = kexec("kafka-topics.sh", "--bootstrap-server", "localhost:9092", "--create",
                "--if-not-exists", "--topic", TOPIC, "--partitions", "6",
                "--replication-factor", "3", "--config", "min.insync.replicas=2", timeout=60)
print(out)
if rc != 0:
    print(f"создание топика упало rc={rc}")
    sys.exit(1)

# 3. Исходный ISR
rc, out, parts = describe()
print(out)
print(f"[{ts()}] ISR: {isr_summary(parts)}")
if len(parts) != 6 or any(len(p["isr"]) != 3 for p in parts):
    print("ожидали 6 партиций с ISR из 3 реплик")
    sys.exit(1)
print("исходный ISR полный: 6 партиций x 3 реплики")
