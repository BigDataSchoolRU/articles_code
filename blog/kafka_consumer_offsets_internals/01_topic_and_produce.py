# kafka_consumer_offsets_internals: apache/kafka 4.3.2 (образ из compose.yaml), Python stdlib. Реальный брокер, не модель.
# Сценарий: топик на 3 партиции и 100 сообщений.
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import time

import kcli

kcli.wait_ready()

# Чистим следы прошлого прогона, чтобы демо было повторяемым
kcli.kafka("kafka-consumer-groups", "--bootstrap-server", kcli.BOOT, "--delete", "--group", kcli.GROUP)
kcli.kafka("kafka-topics", "--bootstrap-server", kcli.BOOT, "--delete", "--if-exists", "--topic", kcli.TOPIC)

for _ in range(10):
    rc, out, err = kcli.kafka("kafka-topics", "--bootstrap-server", kcli.BOOT, "--create",
                              "--topic", kcli.TOPIC, "--partitions", "3", "--replication-factor", "1")
    if rc == 0:
        break
    time.sleep(3)  # удаление топика может ещё завершаться
kcli.show("kafka-topics --create --partitions 3", rc, out, err)
if rc != 0:
    kcli.fail("не удалось создать топик")

rc, out, err = kcli.kafka("kafka-topics", "--bootstrap-server", kcli.BOOT, "--describe", "--topic", kcli.TOPIC)
kcli.show("kafka-topics --describe", rc, out, err)

# Ключи k0..k99 раскладывают записи по всем партициям
data = "".join(f"k{i}:msg-{i}\n" for i in range(100))
rc, out, err = kcli.kafka("kafka-console-producer", "--bootstrap-server", kcli.BOOT, "--topic", kcli.TOPIC,
                          "--property", "parse.key=true", "--property", "key.separator=:", input_text=data)
kcli.show("kafka-console-producer, 100 сообщений", rc, "", err)
if rc != 0:
    kcli.fail("продюсер завершился с ошибкой")

rc, out, err = kcli.kafka("kafka-get-offsets", "--bootstrap-server", kcli.BOOT, "--topic", kcli.TOPIC)
kcli.show("kafka-get-offsets (LOG-END-OFFSET по партициям)", rc, out, err)
total = sum(int(l.rsplit(":", 1)[1]) for l in out.splitlines() if l.count(":") == 2)
print(f"сумма конечных офсетов: {total}")
if total != 100:
    kcli.fail(f"ожидали 100 записей, получили {total}")
print("OK: топик создан, записано 100 сообщений")
