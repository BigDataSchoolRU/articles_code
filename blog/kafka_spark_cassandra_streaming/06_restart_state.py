# Python 3.12, kafka-python==2.2.15; граничный случай: перезапуск с тем же checkpoint, новые тики и повторы старых событий
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent / 'lib'))
sys.path.insert(0, str(Path(__file__).parent / 'spark_job'))
from cluster import cql_int, fail, run_job  # noqa: E402
import gen  # noqa: E402

prod = json.loads(Path('data/produced.json').read_text())
prev = json.loads(Path('data/job_summary.json').read_text())
first, last = prod['ticks'], prod['ticks'] + 2
base_ts, seed = prod['base_ts'], prod['seed']

# Два новых тика и повторная отправка последнего тика первого запуска: его события уже обработаны,
# по времени они новее watermark, так что отсечь их может только сохранённое состояние дедупликации
old_keys = gen.keys(0, first, base_ts, seed)
new_msgs, _ = gen.messages(first - 1, last, base_ts, seed)
new_unique = {(m['vehicle_id'], m['ts']) for m in new_msgs} - old_keys
stats = gen.produce(first - 1, last, base_ts, seed)
print(f'отправлено: {stats["sent"]}, из них новых уникальных событий: {len(new_unique)}, '
      f'повторов уже обработанных в прошлом запуске: {len({(m["vehicle_id"], m["ts"]) for m in new_msgs} & old_keys)}')

# Тот же checkpoint: Spark продолжает с сохранённых смещений и с сохранённым состоянием дедупликации
total = run_job()
print(f'прочитано: {total["input"]}, после dropDuplicates: {total["after_dedup"]}, сопоставлено: {total["matched"]}')

if total['input'] != stats['sent']:
    fail(f'второй запуск прочитал {total["input"]}, а отправлено {stats["sent"]}: смещения из checkpoint не сработали')
if total['after_dedup'] != len(new_unique):
    fail(f'после дедупликации {total["after_dedup"]}, ожидалось {len(new_unique)}: состояние дедупликации не отсекло повторы прошлого запуска')

expected = prev['matched'] + total['matched']
actual = cql_int('SELECT SUM(n_positions) FROM transit.segment_metrics')
print(f'сумма n_positions: {actual}, ожидалось {prev["matched"]} + {total["matched"]} = {expected}')
if actual != expected:
    fail('счётчики окон не сложились между запусками')
Path('data/job_summary.json').write_text(json.dumps({**total, 'matched': expected}, indent=2))
print('перезапуск с checkpoint согласован')
