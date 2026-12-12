-- PostgreSQL 18.4, прогнано на стенде 2026-12-12
-- Какие запросы B-tree индекс ускоряет, а какие нет: планы EXPLAIN на таблице orders из btree_structure.sql


-- часовой пояс фиксирован, чтобы даты в выводе не зависели от настроек сервера
SET TimeZone = 'UTC';
-- 1. точечный поиск по ключу: Index Scan, несколько чтений страниц
EXPLAIN (ANALYZE, BUFFERS, COSTS OFF, SUMMARY OFF)
SELECT * FROM orders WHERE id = 777777;

-- 2. диапазон по ключу: спуск к первому листу, дальше чтение листов по цепочке
EXPLAIN (ANALYZE, BUFFERS, COSTS OFF, SUMMARY OFF)
SELECT * FROM orders WHERE id BETWEEN 500000 AND 500100;

-- 3. сортировка с LIMIT: индекс уже отсортирован, Sort в плане не нужен
EXPLAIN (ANALYZE, BUFFERS, COSTS OFF, SUMMARY OFF)
SELECT id, created_at FROM orders ORDER BY id DESC LIMIT 5;

-- 4. Index Only Scan: все нужные колонки есть в индексе, таблицу читать не надо
EXPLAIN (ANALYZE, BUFFERS, COSTS OFF, SUMMARY OFF)
SELECT count(*) FROM orders WHERE id BETWEEN 1 AND 100000;

-- 5. фильтр по колонке без индекса: остаётся последовательное чтение всей таблицы
EXPLAIN (ANALYZE, BUFFERS, COSTS OFF, SUMMARY OFF)
SELECT * FROM orders WHERE amount = 1234.56;

-- 6. функция над колонкой ломает индекс: B-tree хранит id, а не id % 1000
EXPLAIN (ANALYZE, BUFFERS, COSTS OFF, SUMMARY OFF)
SELECT * FROM orders WHERE id % 1000 = 7 LIMIT 3;

-- 7. многоколоночный индекс и условие только на вторую колонку: skip scan в PostgreSQL 18
CREATE INDEX IF NOT EXISTS orders_customer_created ON orders (customer_id, created_at);
ANALYZE orders;
EXPLAIN (ANALYZE, BUFFERS, COSTS OFF, SUMMARY OFF)
SELECT customer_id, created_at FROM orders
WHERE created_at = timestamptz '2026-01-02 00:00:00';
