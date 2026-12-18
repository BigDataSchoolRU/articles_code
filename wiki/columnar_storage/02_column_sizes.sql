-- ClickHouse 25.8 (образ clickhouse/clickhouse-server:25.8). Происхождение: проверено прогоном на стенде 2026-12-18.
-- Механизм: сжатие по столбцам. Каждый столбец сжимается отдельно, поэтому коэффициент
-- зависит от кардинальности и порядка значений именно в этом столбце.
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

-- Один кусок, чтобы размеры не зависели от хода фоновых слияний.
OPTIMIZE TABLE demo.events FINAL;

-- Размер каждого столбца на диске и до сжатия.
-- Ожидаемая картина: отсортированный event_time и столбцы LowCardinality сжимаются сильно,
-- почти случайный payload почти не сжимается и занимает основную долю таблицы.
SELECT
    name,
    type,
    formatReadableSize(data_uncompressed_bytes)                AS uncompressed,
    formatReadableSize(data_compressed_bytes)                  AS compressed,
    round(data_uncompressed_bytes / data_compressed_bytes, 2)  AS ratio
FROM system.columns
WHERE database = 'demo' AND table = 'events'
ORDER BY data_compressed_bytes DESC
FORMAT PrettyCompactMonoBlock;

-- Итог по таблице: сумма по столбцам.
SELECT
    formatReadableSize(sum(data_uncompressed_bytes))                     AS uncompressed,
    formatReadableSize(sum(data_compressed_bytes))                       AS compressed,
    round(sum(data_uncompressed_bytes) / sum(data_compressed_bytes), 2)  AS ratio
FROM system.columns
WHERE database = 'demo' AND table = 'events'
FORMAT PrettyCompactMonoBlock;
