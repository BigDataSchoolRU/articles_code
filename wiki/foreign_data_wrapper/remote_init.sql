-- pin: postgres:18.1, выполняется entrypoint-ом образа на сервере remote при первом старте. Происхождение: проверено прогоном на стенде 2026-12-19.
-- Данные детерминированы: одинаковые числа при каждом запуске стенда.
CREATE SCHEMA sales;

CREATE TABLE sales.customers (
    id     int  PRIMARY KEY,
    region text NOT NULL
);

INSERT INTO sales.customers (id, region)
SELECT g, (ARRAY['north', 'south', 'east', 'west'])[g % 4 + 1]
FROM generate_series(1, 1000) AS g;

CREATE TABLE sales.orders (
    id          bigint        PRIMARY KEY,
    customer_id int           NOT NULL REFERENCES sales.customers (id),
    amount      numeric(10,2) NOT NULL,
    created_at  timestamptz   NOT NULL
);

-- 200 000 заказов: amount от 0.5 до 999.5, ровно 10% строк с amount > 900
INSERT INTO sales.orders (id, customer_id, amount, created_at)
SELECT g,
       g % 1000 + 1,
       (g % 1000) + 0.5,
       timestamptz '2026-01-01 00:00:00+00' + g * interval '1 minute'
FROM generate_series(1, 200000) AS g;

CREATE INDEX orders_customer_id_idx ON sales.orders (customer_id);

-- Таблица-приёмник для демонстрации batch_size при INSERT через foreign table
CREATE TABLE sales.orders_inbox (
    id   bigint,
    note text
);

ANALYZE;
