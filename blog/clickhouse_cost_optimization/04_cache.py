# clickhouse-connect 0.8.18, ClickHouse 26.8.62.8: локальный filesystem cache поверх S3-диска, по storing-data.mdx
import sys
from chlib import client, clean, table

c = client()
c.command("DROP TABLE IF EXISTS cached SYNC")
# политика s3_only: единственный том на диске s3_cache, данные сразу пишутся в S3 без MOVE.
# MOVE PARTITION на том, где парты уже лежат, сервер отклоняет ошибкой, поэтому явный перенос не нужен.
c.command("CREATE TABLE cached (ts DateTime, v UInt64, s String) ENGINE = MergeTree ORDER BY ts "
          "SETTINGS storage_policy='s3_only'")
c.command("INSERT INTO cached SELECT now() + number, cityHash64(number), toString(cityHash64(number)) FROM numbers(3000000)")
disks = c.query("SELECT groupUniqArray(disk_name) FROM system.parts "
                "WHERE database=currentDatabase() AND table='cached' AND active").result_rows[0][0]
print("диски партов:", disks)
if list(disks) != ["s3_cache"]:
    print("ожидались парты только на диске s3_cache")
    sys.exit(1)
# очищаем кэш, чтобы первый прогон гарантированно читал из S3
c.command("SYSTEM DROP FILESYSTEM CACHE")

try:
    for i in (1, 2):
        c.query("SELECT sum(v), count(DISTINCT s) FROM cached",
                settings={"enable_filesystem_cache": 1, "log_comment": f"cache_run_{i}", "use_query_cache": 0})
except Exception as e:  # noqa: BLE001
    print("ошибка запроса:", clean(e))
    sys.exit(1)
c.command("SYSTEM FLUSH LOGS")
rows = c.query(
    "SELECT log_comment, query_duration_ms, "
    "ProfileEvents['CachedReadBufferReadFromSourceBytes'] AS from_s3, "
    "ProfileEvents['CachedReadBufferReadFromCacheBytes'] AS from_cache "
    "FROM system.query_log WHERE type='QueryFinish' AND log_comment LIKE 'cache_run_%' "
    "ORDER BY event_time_microseconds DESC LIMIT 2").result_rows
rows.sort()
table(rows, ["run", "ms", "bytes_from_s3", "bytes_from_cache"])
print("размер кэша:", c.query("SELECT formatReadableSize(sum(size)) FROM system.filesystem_cache").result_rows[0][0])
if len(rows) != 2 or rows[1][3] == 0:
    print("второй прогон не прочитал данные из кэша")
    sys.exit(1)
print("второй прогон читал из локального кэша:", rows[1][3], "байт")
