-- pin: postgres:18.1, postgres_fdw из contrib того же образа. Происхождение: проверено прогоном на стенде 2026-12-19.
-- Запуск: на сервере local, psql -U postgres -d postgres -X -v ON_ERROR_STOP=1 < 02_pushdown_explain.sql
-- Показывает, какая часть запроса уходит на remote (строка Remote SQL), а какая выполняется локально.
\set ON_ERROR_STOP on

-- Подготовка: те же объекты, что в 01, создаются только если их ещё нет.
CREATE EXTENSION IF NOT EXISTS postgres_fdw;
CREATE SERVER IF NOT EXISTS shop_remote
    FOREIGN DATA WRAPPER postgres_fdw
    OPTIONS (host 'remote', port '5432', dbname 'shop');
CREATE USER MAPPING IF NOT EXISTS FOR CURRENT_USER
    SERVER shop_remote OPTIONS (user 'postgres');
CREATE SCHEMA IF NOT EXISTS shop;
CREATE FOREIGN TABLE IF NOT EXISTS shop.orders (
    id bigint, customer_id int, amount numeric(10,2), created_at timestamptz
) SERVER shop_remote OPTIONS (schema_name 'sales', table_name 'orders');
CREATE FOREIGN TABLE IF NOT EXISTS shop.customers (
    id int, region text
) SERVER shop_remote OPTIONS (schema_name 'sales', table_name 'customers');

-- Запрос 1. Фильтр и агрегат на встроенных immutable-операторах.
-- Ожидание по документации: WHERE и GROUP BY попадают в Remote SQL,
-- Foreign Scan возвращает уже сгруппированные строки (около 100), а не 20 000 исходных.
\echo '== 1. фильтр + агрегат: всё уходит на remote'
EXPLAIN (ANALYZE, VERBOSE, COSTS OFF, TIMING OFF, SUMMARY OFF)
SELECT customer_id, sum(amount)
FROM shop.orders
WHERE amount > 900
GROUP BY customer_id;

-- Запрос 2. В WHERE добавлена volatile-функция random().
-- postgres_fdw отправляет на remote только безопасные условия: amount > 900 уходит в Remote SQL,
-- random() < 0.5 остаётся строкой Filter над Foreign Scan, агрегат тоже считается локально.
\echo '== 2. volatile-функция: условие делится на удалённую и локальную части'
EXPLAIN (ANALYZE, VERBOSE, COSTS OFF, TIMING OFF, SUMMARY OFF)
SELECT count(*)
FROM shop.orders
WHERE amount > 900
  AND random() < 0.5;

-- Запрос 3. JOIN двух foreign tables одного сервера под одним user mapping.
-- Ожидание: соединение выполняется на remote, в плане один Foreign Scan с JOIN внутри Remote SQL.
\echo '== 3. join двух foreign tables одного сервера'
EXPLAIN (VERBOSE, COSTS OFF)
SELECT c.region, count(*)
FROM shop.orders o
JOIN shop.customers c ON c.id = o.customer_id
WHERE o.amount > 990
GROUP BY c.region;
