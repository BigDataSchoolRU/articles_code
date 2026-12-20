-- ClickHouse 25.8 (образ clickhouse/clickhouse-server:25.8). Происхождение: проверено прогоном на стенде 2026-12-20.

-- Файл самодостаточен: своя база obt_stale_demo и свой крошечный набор,
-- чтобы расхождение было видно глазами. От join_vs_obt.sql не зависит.
DROP DATABASE IF EXISTS obt_stale_demo;
CREATE DATABASE obt_stale_demo;
USE obt_stale_demo;

-- Мутация ALTER ... UPDATE по умолчанию асинхронная, ждём её завершения
SET mutations_sync = 2;

CREATE TABLE customers
(
    customer_id UInt32,
    name        String,
    region      String
)
ENGINE = MergeTree
ORDER BY customer_id;

INSERT INTO customers VALUES (1, 'Анна', 'Сибирь'), (2, 'Борис', 'Сибирь'), (3, 'Вера', 'Урал');

CREATE TABLE orders
(
    order_id    UInt64,
    order_date  Date,
    customer_id UInt32,
    amount      Decimal(12, 2)
)
ENGINE = MergeTree
ORDER BY order_id;

INSERT INTO orders VALUES (1, '2026-03-01', 1, 100), (2, '2026-03-02', 2, 200), (3, '2026-03-03', 3, 50), (4, '2026-03-04', 2, 70);

-- OBT: регион клиента копируется в строку заказа в момент сборки
CREATE TABLE orders_obt
(
    order_id        UInt64,
    order_date      Date,
    customer_id     UInt32,
    amount          Decimal(12, 2),
    customer_name   String,
    customer_region String
)
ENGINE = MergeTree
ORDER BY (customer_region, order_date);

INSERT INTO orders_obt
SELECT o.order_id, o.order_date, o.customer_id, o.amount, c.name, c.region
FROM orders AS o
INNER JOIN customers AS c ON c.customer_id = o.customer_id;

SELECT 'Шаг 1: до изменения измерения OBT и JOIN согласованы (Сибирь 370, Урал 50)' AS step;

SELECT customer_region AS region, sum(amount) AS revenue_obt
FROM orders_obt
GROUP BY region
ORDER BY region;

-- Меняем атрибут в измерении: Борис переехал из Сибири на Урал
ALTER TABLE customers UPDATE region = 'Урал' WHERE customer_id = 2;

SELECT 'Шаг 2: JOIN уже видит новый регион (Сибирь 100, Урал 320)' AS step;

SELECT c.region AS region, sum(o.amount) AS revenue_join
FROM orders AS o
INNER JOIN customers AS c ON c.customer_id = o.customer_id
GROUP BY region
ORDER BY region;

SELECT 'Шаг 3: OBT хранит регион на момент сборки (по-прежнему Сибирь 370, Урал 50)' AS step;

SELECT customer_region AS region, sum(amount) AS revenue_obt
FROM orders_obt
GROUP BY region
ORDER BY region;

-- Пересборка: единственный способ довезти изменение измерения до OBT.
-- Здесь таблица крошечная, поэтому TRUNCATE и повторная вставка.
-- На больших объёмах пересобирают затронутые партиции или подменяют таблицу целиком.
TRUNCATE TABLE orders_obt;

INSERT INTO orders_obt
SELECT o.order_id, o.order_date, o.customer_id, o.amount, c.name, c.region
FROM orders AS o
INNER JOIN customers AS c ON c.customer_id = o.customer_id;

SELECT 'Шаг 4: после пересборки OBT совпадает с JOIN (Сибирь 100, Урал 320)' AS step;

-- Обратите внимание: пересборка переписала и историю. Старые заказы Бориса
-- теперь тоже числятся за Уралом. Если нужен регион на дату заказа,
-- его фиксируют при сборке по версионному измерению, а не пересобирают по текущему.
SELECT customer_region AS region, sum(amount) AS revenue_obt
FROM orders_obt
GROUP BY region
ORDER BY region;
