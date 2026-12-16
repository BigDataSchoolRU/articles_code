# ClickHouse 26.8.62.8, requests 2.32.5. Сгенерировано по брифу, до квитанционного прогона не запускалось.
import sys

sys.dont_write_bytecode = True
from lib.ch import measured, q, show, wait_ready

wait_ready()

# Индексов на таблице ещё нет: это базовый уровень для сравнения
show("индексы пропуска до ALTER",
     "SELECT name, type, expr FROM system.data_skipping_indices WHERE table = 'logs' FORMAT TSVWithNames")

sql = "SELECT count() FROM logs WHERE hasAllTokens(doc.msg, 'deadlock')"
show("EXPLAIN indexes = 1 без индекса", "EXPLAIN indexes = 1 " + sql)
for i in range(3):
    res, st = measured(sql)
    print(f"прогон {i + 1}: count={res}, wall={st['wall_ms']:.1f} мс, query_log={st['log_ms']} мс, "
          f"read_rows={st['read_rows']}, read={st['read_size']}")

# Проверка корректности независимым способом
check = q("SELECT count() FROM logs WHERE position(doc.msg, 'deadlock') > 0").strip()
print(f"проверка через position(): {check}")
if check != res:
    raise SystemExit("hasAllTokens и position дали разные результаты")
print("OK")
