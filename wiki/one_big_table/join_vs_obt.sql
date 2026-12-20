-- ClickHouse 25.8 (образ clickhouse/clickhouse-server:25.8). Цифры брать только из реального вывода. Происхождение: проверено прогоном на стенде 2026-12-20.

-- Файл самодостаточен: создаёт базу obt_demo с нуля, повторный запуск безопасен.
DROP DATABASE IF EXISTS obt_demo;
CREATE DATABASE obt_demo;
USE obt_demo;
SET log_queries = 1;

-- =====================================================================
-- Блок 1. Схема «звезда»: факт и два измерения, запрос с JOIN как точка отсчёта
-- =====================================================================

-- Измерение «клиенты»: 200 тысяч строк, 8 регионов, 3 сегмента
CREATE TABLE customers
(
    customer_id UInt32,
    region      LowCardinality(String),
    segment     LowCardinality(String),
    city        String
)
ENGINE = MergeTree
ORDER BY customer_id;

-- Данные детерминированные: cityHash64 вместо rand(), чтобы прогон повторялся
INSERT INTO customers
SELECT
    toUInt32(number + 1),
    ['Центр', 'Северо-Запад', 'Юг', 'Поволжье', 'Урал', 'Сибирь', 'Дальний Восток', 'Кавказ'][cityHash64(number, 1) % 8 + 1],
    ['розница', 'малый бизнес', 'корпоративный'][cityHash64(number, 2) % 3 + 1],
    concat('Город ', toString(cityHash64(number, 3) % 300))
FROM numbers(200000);

-- Измерение «товары»: 5 тысяч строк, 12 категорий
CREATE TABLE products
(
    product_id   UInt32,
    category     LowCardinality(String),
    brand        LowCardinality(String),
    product_name String
)
ENGINE = MergeTree
ORDER BY product_id;

INSERT INTO products
SELECT
    toUInt32(number + 1),
    ['Электроника', 'Одежда', 'Обувь', 'Книги', 'Продукты', 'Мебель', 'Спорт', 'Игрушки', 'Косметика', 'Инструменты', 'Автотовары', 'Зоотовары'][cityHash64(number, 4) % 12 + 1],
    concat('Бренд ', toString(cityHash64(number, 5) % 50)),
    concat('Товар ', toString(number + 1))
FROM numbers(5000);

-- Факт «заказы»: 20 млн строк за 730 дней (2025-01-01 .. 2026-12-31).
-- В факте только ключи измерений, поэтому сортировать его можно
-- лишь по своим колонкам: по региону клиента отсортировать нельзя.
CREATE TABLE orders
(
    order_id    UInt64,
    order_date  Date,
    customer_id UInt32,
    product_id  UInt32,
    quantity    UInt8,
    amount      Decimal(12, 2)
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(order_date)
ORDER BY (order_date, customer_id);

-- Даты идут по возрастанию number, чтобы блок вставки не дробился на все партиции сразу
INSERT INTO orders
SELECT
    number + 1,
    addDays(toDate('2025-01-01'), toUInt16(intDiv(number * 730, 20000000))),
    toUInt32(cityHash64(number, 11) % 200000 + 1),
    toUInt32(cityHash64(number, 12) % 5000 + 1),
    toUInt8(cityHash64(number, 13) % 5 + 1),
    toDecimal64(cityHash64(number, 14) % 500000, 2) / 100
FROM numbers(20000000);

-- Домерживаем куски, чтобы read_rows не зависел от того, успели ли пройти фоновые слияния
OPTIMIZE TABLE orders FINAL;

SELECT 'Блок 1: выручка по категориям, Сибирь, март 2026, запрос с JOIN' AS step;

-- Точка отсчёта: два JOIN выполняются при каждом запросе.
-- Фильтр по дате отсекает партиции факта, но фильтр по региону живёт в измерении:
-- строки факта за весь месяц читаются целиком и отсеиваются уже после соединения.
SELECT
    p.category    AS product_category,
    count()       AS orders_cnt,
    sum(o.amount) AS revenue
FROM orders AS o
INNER JOIN customers AS c ON c.customer_id = o.customer_id
INNER JOIN products AS p ON p.product_id = o.product_id
WHERE o.order_date >= '2026-03-01'
  AND o.order_date < '2026-04-01'
  AND c.region = 'Сибирь'
GROUP BY product_category
ORDER BY revenue DESC
SETTINGS log_comment = 'obt_demo_join';

-- =====================================================================
-- Блок 2. Сборка OBT: тот же JOIN, но один раз, при записи
-- =====================================================================

-- Атрибуты измерений становятся обычными колонками факта.
-- Отсюда главный выигрыш: атрибут измерения можно поставить в ключ сортировки.
-- PARTITION BY и ORDER BY подобраны под типовой фильтр «регион + период».
CREATE TABLE orders_obt
(
    order_id          UInt64,
    order_date        Date,
    customer_id       UInt32,
    product_id        UInt32,
    quantity          UInt8,
    amount            Decimal(12, 2),
    customer_region   LowCardinality(String),
    customer_segment  LowCardinality(String),
    customer_city     String,
    product_category  LowCardinality(String),
    product_brand     LowCardinality(String),
    product_name      String
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(order_date)
ORDER BY (customer_region, order_date);

-- Зерно OBT равно зерну факта: одна строка на заказ.
-- Оба измерения присоединяются по уникальному ключу, поэтому строки не размножаются.
INSERT INTO orders_obt
SELECT
    o.order_id,
    o.order_date,
    o.customer_id,
    o.product_id,
    o.quantity,
    o.amount,
    c.region,
    c.segment,
    c.city,
    p.category,
    p.brand,
    p.product_name
FROM orders AS o
INNER JOIN customers AS c ON c.customer_id = o.customer_id
INNER JOIN products AS p ON p.product_id = o.product_id
SETTINGS log_comment = 'obt_demo_build';

OPTIMIZE TABLE orders_obt FINAL;

SELECT 'Блок 2: проверка зерна, число строк в факте и в OBT должно совпасть' AS step;

SELECT
    (SELECT count() FROM orders)     AS fact_rows,
    (SELECT count() FROM orders_obt) AS obt_rows;

-- Цена денормализации на диске: атрибуты измерений повторяются в каждой строке
SELECT
    table,
    sum(rows)                                       AS rows,
    formatReadableSize(sum(data_compressed_bytes))   AS on_disk,
    formatReadableSize(sum(data_uncompressed_bytes)) AS uncompressed,
    count()                                         AS parts
FROM system.parts
WHERE database = 'obt_demo' AND active
GROUP BY table
ORDER BY table;

-- =====================================================================
-- Блок 3. Тот же вопрос к OBT без JOIN и сравнение по system.query_log
-- =====================================================================

SELECT 'Блок 3: тот же запрос к OBT, результат должен совпасть с блоком 1' AS step;

-- Регион стоит первым в ключе сортировки, период отсекается партицией:
-- движок читает только гранулы нужного региона и только три колонки.
SELECT
    product_category,
    count()     AS orders_cnt,
    sum(amount) AS revenue
FROM orders_obt
WHERE order_date >= '2026-03-01'
  AND order_date < '2026-04-01'
  AND customer_region = 'Сибирь'
GROUP BY product_category
ORDER BY revenue DESC
SETTINGS log_comment = 'obt_demo_obt';

-- Журнал запросов пишется асинхронно, сбрасываем его на диск принудительно
SYSTEM FLUSH LOGS;

SELECT 'Блок 3: сколько прочитал каждый вариант' AS step;

-- Сравниваем прежде всего read_rows и read_size: они не зависят от прогрева кэша.
-- query_duration_ms на одном прогоне шумит, выводы по нему не делаем.
SELECT
    log_comment                      AS variant,
    read_rows,
    formatReadableSize(read_bytes)   AS read_size,
    read_bytes,
    formatReadableSize(memory_usage) AS peak_memory,
    query_duration_ms
FROM system.query_log
WHERE type = 'QueryFinish'
  AND event_date >= today() - 1
  AND log_comment IN ('obt_demo_join', 'obt_demo_obt', 'obt_demo_build')
ORDER BY event_time_microseconds DESC
LIMIT 1 BY log_comment;
