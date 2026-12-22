# Python 3.12, kafka-python==2.2.15; синтетический генератор позиций ТС (не данные портала СПб): повторы, шум GPS sigma=15 м, интервал 10 с без пауз
import json
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent / 'lib'))
sys.path.insert(0, str(Path(__file__).parent / 'spark_job'))
from cluster import fail, human  # noqa: E402
import gen  # noqa: E402

TICKS = 60
SEED = 42
# События лежат в прошлом: 60 тиков по 10 с = 10 минут времени событий, отправляем без пауз
base_ts = int(time.time()) - TICKS * gen.TICK_S - 600

stats = gen.produce(0, TICKS, base_ts, SEED)
print(f'отправлено сообщений: {stats["sent"]}')
print(f'уникальных (vehicle_id, ts): {stats["unique"]}')
print(f'повторов: {stats["duplicates"]}')
print(f'грубых скачков GPS (>150 м): {stats["jumps"]}')
print(f'объём значений в топике: {human(stats["bytes"])}')
if stats['sent'] <= stats['unique'] or stats['unique'] == 0:
    fail('генератор не создал повторы, нечего дедуплицировать')

Path('data').mkdir(exist_ok=True)
Path('data/produced.json').write_text(json.dumps(
    {'base_ts': base_ts, 'seed': SEED, 'ticks': TICKS, **stats}, indent=2))
print('сводка записана: data/produced.json')
