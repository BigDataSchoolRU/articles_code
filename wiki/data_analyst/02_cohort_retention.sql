-- PostgreSQL 16.4; запрос написан по документации date_trunc/age/оконных функций, результат на синтетике
-- Шаг 2. Когорта = месяц первой покупки, retention = доля когорты, купившей в месяце N
WITH first_purchase AS (
    SELECT user_id, date_trunc('month', min(order_ts)) AS cohort
    FROM orders
    GROUP BY user_id
),
activity AS (
    -- Один пользователь считается в месяце один раз, сколько бы заказов ни сделал
    SELECT DISTINCT o.user_id, f.cohort, date_trunc('month', o.order_ts) AS active_month
    FROM orders o
    JOIN first_purchase f USING (user_id)
),
counted AS (
    SELECT cohort,
           (extract(year FROM age(active_month, cohort)) * 12
            + extract(month FROM age(active_month, cohort)))::int AS month_n,
           count(*) AS users
    FROM activity
    GROUP BY cohort, month_n
)
SELECT cohort::date AS cohort,
       month_n,
       users,
       -- Знаменатель: размер когорты в месяце 0, берём окном
       round(users::numeric / first_value(users) OVER (PARTITION BY cohort ORDER BY month_n), 3) AS retention
FROM counted
ORDER BY cohort, month_n;
