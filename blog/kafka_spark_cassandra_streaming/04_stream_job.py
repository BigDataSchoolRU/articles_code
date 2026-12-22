# Python 3.12, stdlib; запускает PySpark Structured Streaming (Kafka -> дедупликация -> сопоставление -> foreachBatch в Cassandra), spark 4.2.1, connector 3.5.1
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent / 'lib'))
from cluster import CASS_PKG, KAFKA_PKG, fail, run_job  # noqa: E402

prod = json.loads(Path('data/produced.json').read_text())
print('пакеты Maven:', KAFKA_PKG, CASS_PKG)
print('первый запуск скачивает пакеты в контейнер, это может занять несколько минут')

total = run_job()

print(f'прочитано из Kafka до дедупликации: {total["input"]} (отправлено {prod["sent"]})')
print(f'после dropDuplicates: {total["after_dedup"]} (ожидалось уникальных {prod["unique"]})')
ad = total['after_dedup']
print(f'сопоставлено уверенно (>= 0.8): {total["matched"]} ({100 * total["matched"] / ad:.1f}%)')
print(f'низкая уверенность: {total["low_conf"]} ({100 * total["low_conf"] / ad:.1f}%)')
print(f'вне маршрута (нет кандидатов в 75 м): {total["off_route"]} ({100 * total["off_route"] / ad:.1f}%)')
print(f'микропакетов: {total["batches"]}')

if total['input'] != prod['sent']:
    fail(f'вход {total["input"]} не равен отправленному {prod["sent"]}')
if total['after_dedup'] != prod['unique']:
    fail(f'после дедупликации {total["after_dedup"]}, а уникальных было {prod["unique"]}')
if total['batches'] < 2:
    fail('ожидалось несколько микропакетов при maxOffsetsPerTrigger=250')
if total['matched'] + total['low_conf'] + total['off_route'] != ad:
    fail('сумма классов не равна числу строк после дедупликации')

Path('data/job_summary.json').write_text(json.dumps(total, indent=2))
print('сводка записана: data/job_summary.json')
