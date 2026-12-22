# Python 3.12, stdlib + kafka-python==2.2.15 (только версия); печатает фактические версии стенда
import sys
from importlib.metadata import version
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent / 'lib'))
from cluster import dc, ex, fail, wait_ready  # noqa: E402

# Ждём готовности трёх сервисов
wait_ready()

print('kafka-python на хосте:', version('kafka-python'))

rc, out = dc('ps', '--format', 'table {{.Service}} {{.Image}} {{.Status}}')
print(out.strip())

rc, out = ex('spark', 'java', '-version')
print('java -version (контейнер spark):')
print(out.strip())
if rc != 0:
    fail(f'java -version rc={rc}')

rc, out = ex('spark', 'python3', '--version')
print('python3 (контейнер spark):', out.strip())
if rc != 0:
    fail('в образе apache/spark:4.2.1 нет python3, PySpark-задание запустить нельзя: ' + out[-500:])

rc, out = ex('spark', '/opt/spark/bin/spark-submit', '--version')
for ln in out.splitlines():
    if 'version' in ln.lower() and 'Scala' not in ln:
        print('spark-submit:', ln.strip())
    if 'Using Scala' in ln:
        print('spark-submit:', ln.strip())
if rc != 0:
    fail(f'spark-submit --version rc={rc}: {out[-1500:]}')

rc, out = ex('kafka', '/opt/kafka/bin/kafka-topics.sh', '--version')
print('kafka-topics --version:', out.strip().splitlines()[-1] if out.strip() else '')
if rc != 0:
    fail(f'kafka-topics --version rc={rc}: {out[-1500:]}')

rc, out = ex('cassandra', 'cqlsh', '--version')
print('cqlsh --version:', out.strip())
rc, out = ex('cassandra', 'nodetool', 'version')
print('nodetool version:', out.strip())
if rc != 0:
    fail(f'nodetool version rc={rc}: {out[-1500:]}')
