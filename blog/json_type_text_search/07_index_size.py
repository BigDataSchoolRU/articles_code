# ClickHouse 26.8.62.8, requests 2.32.5. Сгенерировано по брифу, до квитанционного прогона не запускалось.
import sys

sys.dont_write_bytecode = True
from lib.ch import q, show, wait_ready

wait_ready()

show("system.parts: размер таблицы",
     "SELECT name, rows, formatReadableSize(data_compressed_bytes) AS compressed, "
     "formatReadableSize(data_uncompressed_bytes) AS uncompressed "
     "FROM system.parts WHERE table = 'logs' AND active ORDER BY name FORMAT TSVWithNames")

show("system.data_skipping_indices: размер индекса",
     "SELECT name, type, expr, formatReadableSize(data_compressed_bytes) AS compressed, "
     "formatReadableSize(data_uncompressed_bytes) AS uncompressed, "
     "formatReadableSize(marks_bytes) AS marks "
     "FROM system.data_skipping_indices WHERE table = 'logs' FORMAT TSVWithNames")

row = q("SELECT "
        "(SELECT sum(data_compressed_bytes) FROM system.parts WHERE table = 'logs' AND active), "
        "(SELECT sum(data_compressed_bytes) FROM system.data_skipping_indices WHERE table = 'logs' AND name = 'idx_msg')"
        ).strip().split("\t")
table_b, idx_b = float(row[0]), float(row[1])
if table_b <= 0:
    raise SystemExit("не удалось получить размер таблицы")
print(f"индекс idx_msg относительно сжатых данных таблицы: {idx_b / table_b * 100:.1f} %")
print("OK")
