# clickhouse-connect 0.8.18, ClickHouse 26.8.62.8: перенос агрегации во время вставки через MV с AggregatingMergeTree
import sys
from chlib import client, clean, table

c = client()
for t in ("ev_mv", "ev_agg", "ev_raw"):
    c.command(f"DROP TABLE IF EXISTS {t} SYNC")
c.command("CREATE TABLE ev_raw (ts DateTime, region LowCardinality(String), user_id UInt64, amount Float64) "
          "ENGINE = MergeTree ORDER BY (region, ts)")
c.command("CREATE TABLE ev_agg (hour DateTime, region LowCardinality(String), "
          "cnt AggregateFunction(count), total AggregateFunction(sum, Float64), users AggregateFunction(uniq, UInt64)) "
          "ENGINE = AggregatingMergeTree ORDER BY (region, hour)")
c.command("CREATE MATERIALIZED VIEW ev_mv TO ev_agg AS SELECT toStartOfHour(ts) AS hour, region, "
          "countState() AS cnt, sumState(amount) AS total, uniqState(user_id) AS users FROM ev_raw GROUP BY hour, region")
c.command("INSERT INTO ev_raw SELECT toDateTime('2026-11-01') + intDiv(number, 100), "
          "arrayElement(['eu','us','asia','ru'], number % 4 + 1), number % 500000, number % 1000 / 10 "
          "FROM numbers(10000000)")

# clickhouse-connect сам дописывает FORMAT Native, поэтому FORMAT Null в тексте даёт SYNTAX_ERROR (код 62).
# Агрегацию оборачиваем в count() по подзапросу: клиенту уходит одна строка, работа сервера та же.
try:
    n_raw = c.query("SELECT count() FROM (SELECT toStartOfHour(ts) AS h, region, count(), sum(amount), uniq(user_id) "
                    "FROM ev_raw GROUP BY h, region)",
                    settings={"log_comment": "mv_raw", "use_query_cache": 0}).result_rows[0][0]
    n_agg = c.query("SELECT count() FROM (SELECT hour, region, countMerge(cnt), sumMerge(total), uniqMerge(users) "
                    "FROM ev_agg GROUP BY hour, region)",
                    settings={"log_comment": "mv_agg", "use_query_cache": 0}).result_rows[0][0]
except Exception as e:  # noqa: BLE001
    print("ошибка запроса:", clean(e))
    sys.exit(1)
print("групп (hour, region) по сырой таблице:", n_raw)
print("групп (hour, region) по агрегатной таблице:", n_agg)

c.command("SYSTEM FLUSH LOGS")
rows = c.query("SELECT log_comment, read_rows, formatReadableSize(read_bytes), formatReadableSize(memory_usage), query_duration_ms "
               "FROM system.query_log WHERE type='QueryFinish' AND log_comment IN ('mv_raw','mv_agg') "
               "ORDER BY event_time_microseconds DESC LIMIT 2").result_rows
rows.sort(reverse=True)
table(rows, ["query", "read_rows", "read_bytes", "memory", "ms"])
sizes = c.query("SELECT table, formatReadableSize(sum(bytes_on_disk)) FROM system.parts "
                "WHERE active AND database=currentDatabase() AND table IN ('ev_raw','ev_agg') GROUP BY table").result_rows
table(sizes, ["table", "on_disk"])
if len(rows) != 2:
    print("в query_log нет обоих запросов")
    sys.exit(1)
if n_raw != n_agg:
    print("число групп в сырой и агрегатной таблицах не совпало")
    sys.exit(1)
