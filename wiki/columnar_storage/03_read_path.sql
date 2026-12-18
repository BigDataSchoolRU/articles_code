-- ClickHouse 25.8 (образ clickhouse/clickhouse-server:25.8). Происхождение: проверено прогоном на стенде 2026-12-18.
-- Механизм: путь чтения. 1) С диска читаются только столбцы, названные в запросе.
-- 2) По разреженному индексу пропускаются гранулы, не попавшие в фильтр по ключу сортировки.
-- Файл самодостаточен: таблица пересоздаётся и заполняется заново.

CREATE DATABASE IF NOT EXISTS demo;
DROP TABLE IF EXISTS demo.events SYNC;

CREATE TABLE demo.events
(
    event_time  DateTime('UTC'),
    user_id     UInt32,
    country     LowCardinality(String),
    event_type  LowCardinality(String),
    url         String,
    duration_ms UInt32,
    payload     String
)
ENGINE = MergeTree
ORDER BY (event_time, user_id);

INSERT INTO demo.events
SELECT
    toDateTime('2026-01-01 00:00:00', 'UTC') + intDiv(number, 2)        AS event_time,
    toUInt32(cityHash64(number) % 100000)                              AS user_id,
    ['RU', 'KZ', 'BY', 'DE', 'US'][cityHash64(number, 1) % 5 + 1]      AS country,
    ['view', 'click', 'purchase'][cityHash64(number, 2) % 3 + 1]       AS event_type,
    concat('/catalog/item/', toString(cityHash64(number, 3) % 50000))  AS url,
    toUInt32(cityHash64(number, 4) % 60000)                            AS duration_ms,
    concat(hex(cityHash64(number, 5)), hex(cityHash64(number, 6)))     AS payload
FROM numbers(5000000);

OPTIMIZE TABLE demo.events FINAL;

-- Запрос А: агрегат по одному столбцу. Читается только файл столбца duration_ms.
-- log_comment это метка, по которой запрос потом ищется в system.query_log.
SELECT avg(duration_ms)
FROM demo.events
SETTINGS log_comment = 'columnar_one_column';

-- Запрос Б: все столбцы всех строк. FORMAT Null отбрасывает результат, но чтение с диска выполняется полностью.
SELECT *
FROM demo.events
SETTINGS log_comment = 'columnar_all_columns'
FORMAT Null;

-- План чтения для фильтра по первому столбцу ключа сортировки (один час из месяца данных).
-- В блоке Indexes строка Granules показывает, сколько гранул выбрано из общего числа.
EXPLAIN indexes = 1
SELECT sum(duration_ms)
FROM demo.events
WHERE event_time >= '2026-01-10 00:00:00' AND event_time < '2026-01-10 01:00:00';

-- Запрос В: тот же фильтр на деле. Прочитаны должны быть только выбранные гранулы.
SELECT sum(duration_ms)
FROM demo.events
WHERE event_time >= '2026-01-10 00:00:00' AND event_time < '2026-01-10 01:00:00'
SETTINGS log_comment = 'columnar_key_filter';

-- Журнал запросов пишется на диск с задержкой, сбрасываем буфер принудительно.
SYSTEM FLUSH LOGS;

-- Сколько строк и байт прочитал каждый из трёх запросов.
-- read_bytes считается по несжатым данным. LIMIT 1 BY берёт последний запуск с каждой меткой.
SELECT
    log_comment,
    read_rows,
    formatReadableSize(read_bytes)   AS read_size,
    formatReadableSize(memory_usage) AS memory,
    query_duration_ms
FROM system.query_log
WHERE type = 'QueryFinish'
  AND log_comment IN ('columnar_one_column', 'columnar_all_columns', 'columnar_key_filter')
  AND event_time > now() - INTERVAL 30 MINUTE
ORDER BY event_time DESC
LIMIT 1 BY log_comment
FORMAT PrettyCompactMonoBlock;
