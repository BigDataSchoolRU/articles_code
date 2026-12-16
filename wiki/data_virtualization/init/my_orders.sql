-- MySQL 8.4.3 (образ mysql:8.4.3). Происхождение: написан под прогон, выполняется точкой входа образа при первом старте.
-- Источник 2: факты заказов, 20000 строк, customer_id ссылается на customers.id из PostgreSQL
USE sales;

CREATE TABLE orders (
    order_id    INT PRIMARY KEY,
    customer_id INT NOT NULL,
    amount      DECIMAL(10,2) NOT NULL,
    status      VARCHAR(16) NOT NULL,
    created_at  DATE NOT NULL,
    KEY idx_customer (customer_id),
    KEY idx_created (created_at)
);

-- Вспомогательная таблица цифр для генерации последовательности без рекурсии
CREATE TABLE digits (d INT PRIMARY KEY);
INSERT INTO digits VALUES (0),(1),(2),(3),(4),(5),(6),(7),(8),(9);

INSERT INTO orders (order_id, customer_id, amount, status, created_at)
SELECT n,
       1 + (n * 7919) % 1000,
       100 + (n * 37) % 9900 + ((n * 13) % 100) / 100,
       ELT(1 + n % 3, 'paid', 'new', 'cancelled'),
       DATE_ADD('2026-01-01', INTERVAL (n % 330) DAY)
FROM (
    SELECT 1 + d1.d + 10 * d2.d + 100 * d3.d + 1000 * d4.d + 10000 * d5.d AS n
    FROM digits d1
    CROSS JOIN digits d2
    CROSS JOIN digits d3
    CROSS JOIN digits d4
    CROSS JOIN digits d5
    WHERE d5.d < 2
) AS seq;

DROP TABLE digits;

ANALYZE TABLE orders;
