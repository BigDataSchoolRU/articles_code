# Python 3.12, stdlib; создаёт топик Kafka и схему Cassandra, чистит checkpoint Spark для повторного прогона
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent / 'lib'))
from cluster import BOOT, cql, ex, fail, wait_ready  # noqa: E402

wait_ready()

# Один раздел, чтобы порядок событий во времени был строгим и watermark не отбрасывал данные соседнего раздела
rc, out = ex('kafka', '/opt/kafka/bin/kafka-topics.sh', '--bootstrap-server', BOOT, '--create',
             '--if-not-exists', '--topic', 'vehicle_positions', '--partitions', '1', '--replication-factor', '1')
print(out.strip())
if rc != 0:
    fail(f'создание топика rc={rc}')
rc, out = ex('kafka', '/opt/kafka/bin/kafka-topics.sh', '--bootstrap-server', BOOT, '--describe',
             '--topic', 'vehicle_positions')
print(out.strip())

# Схема Cassandra из cql/schema.cql
schema = (Path(__file__).parent / 'cql' / 'schema.cql').read_text()
rc, out = ex('cassandra', 'cqlsh', input=schema, timeout=300)
print(out.strip() or 'схема применена')
if rc != 0:
    fail(f'применение схемы rc={rc}: {out[-1500:]}')

# Чистое состояние для повторного прогона
for t in ('vehicle_last', 'segment_metrics'):
    rc, out = cql(f'TRUNCATE transit.{t}')
    if rc != 0:
        fail(f'TRUNCATE {t} rc={rc}: {out[-1500:]}')
rc, out = ex('spark', 'rm', '-rf', '/tmp/ckpt_demo')
if rc != 0:
    fail(f'очистка checkpoint rc={rc}: {out[-500:]}')

rc, out = cql('DESCRIBE TABLES')
print(out.strip())
if 'vehicle_last' not in out or 'segment_metrics' not in out:
    fail('таблицы vehicle_last и segment_metrics не найдены')
print('топик и таблицы готовы')
