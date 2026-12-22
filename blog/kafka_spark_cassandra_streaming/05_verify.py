# Python 3.12, stdlib; проверочные запросы cqlsh к таблицам vehicle_last и segment_metrics (Cassandra 5.0)
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent / 'lib'))
from cluster import cql, cql_int, fail  # noqa: E402

summary = json.loads(Path('data/job_summary.json').read_text())

n_veh = cql_int('SELECT COUNT(*) FROM transit.vehicle_last')
print(f'строк в vehicle_last: {n_veh}')
rc, out = cql('SELECT vehicle_id, route_id, event_time, segment_id, confidence FROM transit.vehicle_last LIMIT 5')
print(out.strip())

n_win = cql_int('SELECT COUNT(*) FROM transit.segment_metrics')
print(f'строк в segment_metrics: {n_win}')
rc, out = cql('SELECT route_id, segment_id, window_start, n_positions, avg_speed '
              "FROM transit.segment_metrics WHERE route_id = 'R1' AND segment_id = 'R1-S1'")
print(out.strip())

total_pos = cql_int('SELECT SUM(n_positions) FROM transit.segment_metrics')
print(f'сумма n_positions по всем окнам: {total_pos}; сопоставлено заданием: {summary["matched"]}')

if not 0 < n_veh <= 12:
    fail(f'ожидалось от 1 до 12 машин в vehicle_last, получено {n_veh}')
if n_win == 0:
    fail('segment_metrics пуста')
if total_pos != summary['matched']:
    fail('сумма n_positions не совпала с числом сопоставленных позиций: слияние окон между пакетами сломано')
print('таблицы согласованы с выводом задания')
