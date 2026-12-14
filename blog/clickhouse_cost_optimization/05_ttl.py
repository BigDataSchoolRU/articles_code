# clickhouse-connect 0.8.18, ClickHouse 26.8.62.8: TTL с ttl_only_drop_parts=1 удаляет парты целиком без мутаций, по managing-data.mdx
import sys
import time
from chlib import client, table

c = client()
c.command("DROP TABLE IF EXISTS ttl_logs SYNC")
# единица партиционирования совпадает с единицей TTL: день
c.command("CREATE TABLE ttl_logs (ts DateTime, msg String) ENGINE = MergeTree "
          "PARTITION BY toDate(ts) ORDER BY ts TTL ts + INTERVAL 2 DAY "
          "SETTINGS ttl_only_drop_parts = 1, merge_with_ttl_timeout = 1")
c.command("SYSTEM STOP TTL MERGES ttl_logs")
for d in range(5):
    c.command(f"INSERT INTO ttl_logs SELECT now() - INTERVAL {d} DAY - number % 3600, 'm' FROM numbers(200000)")
Q = ("SELECT partition, count() AS parts, sum(rows) FROM system.parts "
     "WHERE database=currentDatabase() AND table='ttl_logs' AND active GROUP BY partition ORDER BY partition")
before = c.query(Q).result_rows
print("== до TTL")
table(before, ["partition", "parts", "rows"])
c.command("SYSTEM START TTL MERGES ttl_logs")
after = before
for _ in range(90):
    time.sleep(1)
    after = c.query(Q).result_rows
    if len(after) < len(before) and len(after) <= 3:
        break
print("\n== после TTL")
table(after, ["partition", "parts", "rows"])
mut = c.command("SELECT count() FROM system.mutations WHERE database=currentDatabase() AND table='ttl_logs'")
print("мутаций в system.mutations:", mut)
print("исчезло партиций:", len(before) - len(after))
if len(after) >= len(before):
    print("парты с просроченными строками не удалены за 90 с")
    sys.exit(1)
