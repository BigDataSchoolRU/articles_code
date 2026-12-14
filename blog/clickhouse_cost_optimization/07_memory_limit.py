# clickhouse-connect 0.8.18, ClickHouse 26.8.62.8: запрос под max_memory_usage_for_user падает с MEMORY_LIMIT_EXCEEDED, по max-memory-usage.mdx
import sys
from chlib import client, clean

c = client()
# без FORMAT Null: clickhouse-connect дописывает свой FORMAT, поэтому результат сворачиваем в count()
SQL = ("SELECT count() FROM (SELECT number % 5000000 AS k, groupArray(number) "
       "FROM numbers(20000000) GROUP BY k)")
print("max_threads по умолчанию:", c.command("SELECT getSetting('max_threads')"))
try:
    c.query(SQL, settings={"max_memory_usage_for_user": 100_000_000, "max_bytes_before_external_group_by": 0})
    print("запрос выполнился без ошибки, лимит не сработал")
    sys.exit(1)
except Exception as e:  # noqa: BLE001
    msg = clean(e)
    print("ошибка лимита:", msg[:3000])
    if "MEMORY_LIMIT_EXCEEDED" not in msg and "code 241" not in msg and "Code: 241" not in msg:
        print("ожидалась ошибка 241 MEMORY_LIMIT_EXCEEDED")
        sys.exit(1)
    print("лимит сработал: код 241 MEMORY_LIMIT_EXCEEDED")
