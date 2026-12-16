-- Trino 476 поверх postgres:16.4 и mysql:8.4.3. Происхождение: написан под прогон по брифу; ожидания в комментариях основаны на общем описании pushdown в JDBC-коннекторах и с документацией не сверены, факт показывает только вывод EXPLAIN.

-- Как читать план. Если условие ушло в источник, оно видно в описании таблицы у узла TableScan
-- (ограничение на колонку или текст удалённого запроса). Если условие осталось в движке,
-- над сканом стоит фильтр с filterPredicate: Trino вычитал строки и отбросил лишние сам.

-- План 1. Фильтры по дате (MySQL) и по сегменту (PostgreSQL) плюс JOIN между источниками.
-- Ожидание: оба фильтра уходят каждый в свою СУБД, а JOIN между каталогами выполняет Trino,
-- потому что ни один источник не видит таблицу другого.
SELECT 'план 1: фильтры в источниках, JOIN в движке' AS step;

EXPLAIN
SELECT c.city,
       sum(o.amount) AS revenue
FROM pg_shop.public.customers AS c
JOIN my_sales.sales.orders AS o
  ON o.customer_id = c.id
WHERE o.created_at >= DATE '2026-10-01'
  AND c.segment = 'b2b'
GROUP BY c.city;

-- План 2. Тот же источник MySQL, но фильтр по строковой колонке.
-- Ожидание: фильтр может остаться в Trino, потому что сравнение строк в MySQL зависит
-- от collation и результат в источнике мог бы отличаться от результата движка.
-- Это и есть предел федерации: таблица читается целиком и по сети едут все строки.
SELECT 'план 2: фильтр по строке в MySQL' AS step;

EXPLAIN
SELECT order_id, amount
FROM my_sales.sales.orders
WHERE status = 'paid';

-- План 3. Агрегат внутри одного источника.
-- Ожидание: GROUP BY и sum целиком уходят в MySQL, Trino получает уже готовые группы.
SELECT 'план 3: агрегат целиком в одном источнике' AS step;

EXPLAIN
SELECT customer_id,
       count(*)    AS orders,
       sum(amount) AS total
FROM my_sales.sales.orders
WHERE created_at >= DATE '2026-10-01'
GROUP BY customer_id;
