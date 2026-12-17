# kafka_consumer_offsets_internals: apache/kafka 4.3.2 (образ из compose.yaml), Python stdlib. Реальный брокер, не модель.
# Сценарий: группа demo читает часть записей, коммитит офсеты, смотрим CURRENT-OFFSET / LOG-END-OFFSET / LAG.
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))

import kcli

kcli.wait_ready()

# max.poll.records=1: позиция двигается только на реально обработанные записи,
# поэтому коммит при закрытии консьюмера равен ровно 40 сообщениям
rc, out, err = kcli.kafka(
    "kafka-console-consumer", "--bootstrap-server", kcli.BOOT, "--topic", kcli.TOPIC,
    "--group", kcli.GROUP, "--from-beginning", "--max-messages", "40", "--timeout-ms", "30000",
    "--consumer-property", "max.poll.records=1")
lines = [l for l in out.splitlines() if l.startswith("msg-")]
print(f"$ kafka-console-consumer --group {kcli.GROUP} --max-messages 40  (rc={rc})")
print(f"прочитано сообщений: {len(lines)}, первые: {lines[:3]}")
if rc != 0 or len(lines) != 40:
    print(err.strip()[-1500:])
    kcli.fail("консьюмер не прочитал 40 сообщений")

rows = kcli.describe()
cur = sum(r[0] or 0 for r in rows.values())
lag = sum(r[2] or 0 for r in rows.values())
end = sum(r[1] or 0 for r in rows.values())
print(f"сумма CURRENT-OFFSET={cur}, LOG-END-OFFSET={end}, LAG={lag}")
if (cur, end, lag) != (40, 100, 60):
    kcli.fail("ожидали 40 / 100 / 60")
print("OK: коммит группы виден через --describe")
