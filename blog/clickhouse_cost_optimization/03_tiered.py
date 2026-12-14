# clickhouse-connect 0.8.18, ClickHouse 26.8.62.8: перенос партов между SSD-томом и S3 (SeaweedFS) через max_data_part_size_bytes, по mergetree.mdx
import sys
from chlib import client, table

c = client()
c.command("DROP TABLE IF EXISTS tiered SYNC")
c.command("CREATE TABLE tiered (ts DateTime, v UInt64, s String) ENGINE = MergeTree ORDER BY ts "
          "SETTINGS storage_policy='hot_cold'")
# пять вставок по 1 млн строк: каждый парт около 32 МБ, больше лимита 8 МБ тома hot, поэтому сразу ложится на cold (s3_cache)
for i in range(5):
    c.command(f"INSERT INTO tiered SELECT now() + number, cityHash64(number + {i} * 1000000), "
              f"toString(cityHash64(number)) FROM numbers({i} * 1000000, 1000000)")
Q = ("SELECT name, disk_name, rows, bytes_on_disk FROM system.parts "
     "WHERE database=currentDatabase() AND table='tiered' AND active ORDER BY name")
print("== после вставок")
table(c.query(Q).result_rows, ["part", "disk", "rows", "bytes"])
# слитый парт (около 160 МБ) тоже больше лимита hot-тома и пишется на cold
c.command("OPTIMIZE TABLE tiered FINAL")
rows = c.query(Q).result_rows
print("\n== после OPTIMIZE FINAL")
table(rows, ["part", "disk", "rows", "bytes"])
if not any(r[1] == "s3_cache" for r in rows):
    print("слитый парт не попал на диск s3_cache")
    sys.exit(1)
