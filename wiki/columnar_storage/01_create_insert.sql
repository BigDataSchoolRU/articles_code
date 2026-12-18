-- ClickHouse 25.8 (образ clickhouse/clickhouse-server:25.8). Происхождение: проверено прогоном на стенде 2026-12-18.
-- Механизм: пакетная вставка в MergeTree. Каждая пачка строк становится отдельным куском (part),
-- внутри куска каждый столбец лежит отдельно и отсортирован по ключу ORDER BY.

CREATE DATABASE IF NOT EXISTS demo;
DROP TABLE IF EXISTS demo.events SYNC;

-- Столбцы разной кардинальности: от трёх значений (event_type) до почти уникальных (payload).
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

-- Одна вставка на 5 млн строк. Сервер режет поток на блоки и пишет каждый блок отдельным куском.
-- event_time растёт монотонно (2 строки в секунду), остальные значения псевдослучайны от номера строки.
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

-- Сколько кусков получилось сразу после вставки.
-- Число может быть меньше числа блоков: фоновые слияния уже могли начаться.
SELECT
    count()                                AS parts,
    sum(rows)                              AS rows,
    sum(marks)                             AS marks,
    formatReadableSize(sum(bytes_on_disk)) AS on_disk
FROM system.parts
WHERE database = 'demo' AND table = 'events' AND active
FORMAT PrettyCompactMonoBlock;

-- Принудительное слияние в один кусок. В проде так не делают: слияния идут в фоне сами.
-- Здесь это нужно, чтобы размеры и число гранул в следующих шагах были стабильны.
OPTIMIZE TABLE demo.events FINAL;

-- После слияния: один кусок, то же число строк.
-- marks это число засечек разреженного индекса, одна засечка на гранулу (index_granularity строк).
SELECT
    count()                                AS parts,
    sum(rows)                              AS rows,
    sum(marks)                             AS marks,
    formatReadableSize(sum(bytes_on_disk)) AS on_disk
FROM system.parts
WHERE database = 'demo' AND table = 'events' AND active
FORMAT PrettyCompactMonoBlock;
