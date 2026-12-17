-- Пин: PostgreSQL 16.4, запуск через psql из образа. Происхождение: авторские запросы по документации PostgreSQL (агрегатные функции, FILTER, percentile_cont); вывод см. в run_output.txt.
\pset null '<NULL>'
\pset footer off

\echo '== 1. Размер и число строк'
SELECT count(*) AS rows,
       pg_size_pretty(pg_total_relation_size('customers_raw')) AS total_size
FROM customers_raw;

\echo '== 2. Полнота и кардинальность по каждому столбцу (NULL, % NULL, distinct)'
-- to_jsonb(t) раскладывает строку на пары столбец/значение, поэтому профиль
-- считается одним проходом по таблице без перечисления столбцов
SELECT e.key AS column_name,
       count(*) AS total,
       count(*) FILTER (WHERE e.value = 'null'::jsonb) AS nulls,
       round(100.0 * count(*) FILTER (WHERE e.value = 'null'::jsonb) / count(*), 2) AS null_pct,
       count(DISTINCT e.value) FILTER (WHERE e.value <> 'null'::jsonb) AS distinct_cnt
FROM customers_raw t
CROSS JOIN LATERAL jsonb_each(to_jsonb(t)) e
GROUP BY e.key
ORDER BY e.key;

\echo '== 3. Числовые столбцы: min / max / avg / медиана / p99'
SELECT 'age' AS column_name,
       min(age) AS min, max(age) AS max, round(avg(age), 2) AS avg,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY age) AS median,
       percentile_cont(0.99) WITHIN GROUP (ORDER BY age) AS p99
FROM customers_raw
UNION ALL
SELECT 'amount',
       min(amount), max(amount), round(avg(amount), 2),
       percentile_cont(0.5) WITHIN GROUP (ORDER BY amount),
       percentile_cont(0.99) WITHIN GROUP (ORDER BY amount)
FROM customers_raw;
-- avg сильно выше медианы у amount: признак выброса, который min/max тоже показывают

\echo '== 4. Выбросы по доменному правилу age вне 0..120'
SELECT count(*) FILTER (WHERE age < 0 OR age > 120) AS age_out_of_range
FROM customers_raw;

\echo '== 5. Длины строк'
SELECT 'email' AS column_name, min(length(email)) AS min_len, max(length(email)) AS max_len,
       count(*) FILTER (WHERE email = '') AS empty_strings
FROM customers_raw
UNION ALL
SELECT 'phone', min(length(phone)), max(length(phone)), count(*) FILTER (WHERE phone = '')
FROM customers_raw
UNION ALL
SELECT 'signup_date', min(length(signup_date)), max(length(signup_date)), count(*) FILTER (WHERE signup_date = '')
FROM customers_raw;

\echo '== 6. Топ значений country (видны ru / RU / Russia)'
SELECT country, count(*) AS cnt,
       round(100.0 * count(*) / sum(count(*)) OVER (), 2) AS pct
FROM customers_raw
GROUP BY country
ORDER BY cnt DESC, country
LIMIT 10;

\echo '== 7. Форматы signup_date (шаблонный профиль)'
SELECT CASE WHEN signup_date IS NULL THEN 'null'
            WHEN signup_date ~ '^\d{4}-\d{2}-\d{2}$' THEN 'YYYY-MM-DD'
            WHEN signup_date ~ '^\d{2}\.\d{2}\.\d{4}$' THEN 'DD.MM.YYYY'
            WHEN signup_date ~ '^\d{2}/\d{2}/\d{4}$' THEN 'MM/DD/YYYY'
            ELSE 'other' END AS date_format,
       count(*) AS cnt
FROM customers_raw
GROUP BY 1
ORDER BY cnt DESC;

\echo '== 8. Дубли'
SELECT count(*) - count(DISTINCT customer_id) AS duplicate_customer_id_rows,
       count(DISTINCT customer_id) AS unique_customer_id
FROM customers_raw;
