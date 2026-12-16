-- PostgreSQL 16.4 (образ postgres:16.4). Происхождение: написан под прогон, выполняется точкой входа образа при первом старте.
-- Источник 1: справочник клиентов, 1000 строк
CREATE TABLE customers (
    id      integer PRIMARY KEY,
    name    text NOT NULL,
    city    text NOT NULL,
    segment varchar(8) NOT NULL
);

INSERT INTO customers (id, name, city, segment)
SELECT g,
       'customer_' || g,
       (ARRAY['Moscow', 'Kazan', 'Novosibirsk', 'Ekaterinburg'])[1 + g % 4],
       CASE WHEN g % 5 = 0 THEN 'b2b' ELSE 'b2c' END
FROM generate_series(1, 1000) AS g;

ANALYZE customers;
