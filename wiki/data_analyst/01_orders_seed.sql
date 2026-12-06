-- PostgreSQL 16.4; синтетические данные через generate_series, значения удержания не реалистичны; исправлено после прогона
-- Шаг 1. Таблица заказов: 600 пользователей, первая покупка в одном из месяцев янв-июн 2024
DROP TABLE IF EXISTS orders;

-- Фиксируем seed, чтобы прогон был воспроизводимым
SELECT setseed(0.42);

CREATE TABLE orders AS
WITH users AS MATERIALIZED (
    -- Месяц первой покупки фиксируется один раз на пользователя
    SELECT g AS user_id,
           date '2024-01-01' + floor(random() * 6)::int * interval '1 month' AS first_month
    FROM generate_series(1, 600) AS g
),
pairs AS MATERIALIZED (
    -- Случайное число считаем в списке выборки материализованного CTE: одно значение на пару (user, k).
    -- Если оставить random() в WHERE рядом только с k, планировщик опускает условие на generate_series,
    -- и решение о возврате принимается один раз на месяц k для всех пользователей сразу.
    SELECT u.user_id, u.first_month, k, random() AS r
    FROM users u
    CROSS JOIN generate_series(0, 6) AS k
)
SELECT row_number() OVER () AS order_id,
       p.user_id,
       -- k = номер месяца от первой покупки, внутри месяца случайный день
       p.first_month + p.k * interval '1 month' + random() * interval '27 days' AS order_ts,
       round((300 + random() * 2700)::numeric, 2) AS amount
FROM pairs p
WHERE (p.k = 0 OR p.r < 0.45 / sqrt(greatest(p.k, 1)))   -- вероятность возврата падает со временем
  AND p.first_month + p.k * interval '1 month' < date '2024-08-01';

-- Проверка: у каждого пользователя есть заказ в месяц первой покупки
SELECT count(*) AS orders, count(DISTINCT user_id) AS users,
       min(order_ts)::date AS first_day, max(order_ts)::date AS last_day
FROM orders;
