-- Пин: PostgreSQL 16.4 (образ postgres:16.4). Происхождение: авторский скрипт, функции generate_series/to_char по документации PostgreSQL; результат см. в run_output.txt.
-- Тестовая таблица с намеренно грязными данными. Всё детерминировано (без random()),
-- чтобы цифры профиля воспроизводились между запусками.
CREATE TABLE customers_raw (
    id          integer PRIMARY KEY,
    customer_id integer,        -- бизнес-ключ, будут дубли
    email       text,           -- NULL, пустые строки, разный регистр
    phone       text,           -- три формата записи + NULL
    age         integer,        -- NULL и выбросы (-1, 999)
    amount      numeric(12,2),  -- NULL и выброс 9999999.99
    signup_date text,           -- смешанные форматы дат
    country     text            -- RU / ru / Russia и т.д.
);

INSERT INTO customers_raw
SELECT
    i,
    cid,
    CASE WHEN cid % 12 = 0 THEN NULL
         WHEN cid % 37 = 0 THEN ''
         WHEN cid % 29 = 0 THEN upper('user' || cid || '@example.com')
         ELSE 'user' || cid || '@example.com' END,
    CASE WHEN cid % 9 = 0 THEN NULL
         WHEN cid % 3 = 0 THEN '+7 9' || lpad((cid % 100)::text, 2, '0') || ' ' || lpad((cid % 1000000)::text, 6, '0')
         WHEN cid % 3 = 1 THEN '89' || lpad((cid % 1000000000)::text, 9, '0')
         ELSE '(9' || lpad((cid % 100)::text, 2, '0') || ') ' || lpad((cid % 10000000)::text, 7, '0') END,
    CASE WHEN cid % 100 = 0 THEN NULL
         WHEN cid % 997 = 0 THEN 999
         WHEN cid % 499 = 0 THEN -1
         ELSE 18 + (cid * 7919) % 60 END,
    CASE WHEN cid % 40 = 0 THEN NULL
         WHEN cid % 5003 = 0 THEN 9999999.99
         ELSE 10 + ((cid::bigint * 104729) % 100000) / 100.0 END,
    CASE WHEN cid % 31 = 0 THEN NULL
         WHEN cid % 4 = 1 THEN to_char(date '2020-01-01' + (cid % 1500), 'DD.MM.YYYY')
         WHEN cid % 4 = 2 THEN to_char(date '2020-01-01' + (cid % 1500), 'MM/DD/YYYY')
         ELSE to_char(date '2020-01-01' + (cid % 1500), 'YYYY-MM-DD') END,
    CASE WHEN cid % 10 < 6 THEN 'RU'
         WHEN cid % 10 = 6 THEN 'KZ'
         WHEN cid % 10 = 7 THEN 'BY'
         WHEN cid % 10 = 8 THEN 'ru'
         WHEN cid % 50 = 9 THEN NULL
         ELSE 'Russia' END
FROM (
    -- каждая 20-я строка повторяет customer_id предыдущей: полные дубли бизнес-ключа
    SELECT i, CASE WHEN i % 20 = 0 THEN i - 1 ELSE i END AS cid
    FROM generate_series(1, 200000) AS i
) s;

ANALYZE customers_raw;
