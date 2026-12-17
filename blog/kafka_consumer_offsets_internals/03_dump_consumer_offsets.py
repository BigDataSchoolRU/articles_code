# kafka_consumer_offsets_internals: apache/kafka 4.3.2 (образ из compose.yaml), Python stdlib. Реальный брокер.
# Сценарий: находим партицию __consumer_offsets группы orders-app и читаем сегмент через kafka-dump-log --offsets-decoder.
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))

import kcli

kcli.wait_ready()

# Партиция координатора: abs(hashCode(group.id)) % offsets.topic.num.partitions (по умолчанию 50)
h = 0
for ch in kcli.GROUP:
    h = (31 * h + ord(ch)) & 0xFFFFFFFF
part = (h & 0x7FFFFFFF) % 50
print(f"группа {kcli.GROUP}: hashCode & 0x7fffffff = {h & 0x7FFFFFFF}, партиция __consumer_offsets-{part}")

rc, out, err = kcli.dc(["sh", "-c", f"find /tmp /var/lib/kafka -path '*__consumer_offsets-{part}/*.log' 2>/dev/null"])
segs = [l.strip() for l in out.splitlines() if l.strip()]
kcli.show(f"find сегментов __consumer_offsets-{part}", rc, "\n".join(segs), err)
if not segs:
    kcli.fail("сегмент не найден: выполните 02_commit_and_describe.py")
seg = segs[0]

rc, out, err = kcli.dc(["stat", "-c", "%s", seg])
if rc == 0 and out.strip().isdigit():
    print(f"размер сегмента: {kcli.fmt_size(int(out.strip()))}")

rc, out, err = kcli.kafka("kafka-dump-log", "--files", seg, "--offsets-decoder")
if rc != 0:
    kcli.show("kafka-dump-log --offsets-decoder", rc, out, err)
    kcli.fail("kafka-dump-log завершился с ошибкой")
lines = out.splitlines()
print(f"$ kafka-dump-log --files <сегмент> --offsets-decoder  (строк вывода: {len(lines)})")
for l in lines[:60]:
    print(l[:600])
if len(lines) > 60:
    print(f"... ещё {len(lines) - 60} строк")

# Запись коммита офсета: ключ с типом 1 и полями group, topic, partition
matched = [l for l in lines if f'"group":"{kcli.GROUP}","topic":"{kcli.TOPIC}"' in l]
print(f"записей коммита офсета группы {kcli.GROUP} по топику {kcli.TOPIC}: {len(matched)}")
if not matched:
    kcli.fail(f"в сегменте нет записей коммита группы {kcli.GROUP}")
print("OK: коммиты группы найдены в __consumer_offsets")
