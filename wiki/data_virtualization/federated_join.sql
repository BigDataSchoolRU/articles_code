-- Trino 476 поверх postgres:16.4 и mysql:8.4.3. Происхождение: написан под прогон по брифу, вывода прогона на момент написания нет.

-- Шаг 1. Федеративный запрос: клиенты лежат в PostgreSQL, заказы в MySQL.
-- Данные никуда не копируются: Trino читает оба источника через коннекторы и сводит строки сам.
SELECT 'шаг 1: JOIN PostgreSQL и MySQL одним запросом' AS step;

SELECT c.city,
       count(*)      AS paid_orders,
       sum(o.amount) AS revenue
FROM pg_shop.public.customers AS c
JOIN my_sales.sales.orders AS o
  ON o.customer_id = c.id
WHERE o.status = 'paid'
GROUP BY c.city
ORDER BY revenue DESC;

-- Шаг 2. Виртуальное представление: в каталоге virt сохраняется только текст запроса.
-- Потребитель видит одну таблицу и не знает, что за ней две разные СУБД.
SELECT 'шаг 2: CREATE VIEW как виртуальное представление' AS step;

CREATE OR REPLACE VIEW virt.default.customer_orders AS
SELECT o.order_id,
       o.created_at,
       o.amount,
       o.status,
       c.id AS customer_id,
       c.name AS customer_name,
       c.city,
       c.segment
FROM my_sales.sales.orders AS o
JOIN pg_shop.public.customers AS c
  ON c.id = o.customer_id;

-- Шаг 3. Запрос к представлению: при каждом обращении оно разворачивается в исходный JOIN,
-- поэтому результат всегда отражает текущее состояние источников.
SELECT 'шаг 3: запрос к представлению' AS step;

SELECT segment,
       count(*)                AS orders,
       round(avg(amount), 2)   AS avg_amount
FROM virt.default.customer_orders
WHERE created_at >= DATE '2026-10-01'
GROUP BY segment
ORDER BY segment;

-- Шаг 4. Что именно хранит слой виртуализации: определение, а не данные.
SELECT 'шаг 4: определение представления' AS step;

SHOW CREATE VIEW virt.default.customer_orders;
