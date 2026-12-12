-- PostgreSQL 18.4, pageinspect 1.13, прогнано на стенде 2026-12-12
-- Устройство B-tree индекса изнутри: метастраница, корень, внутренние страницы и листья


-- часовой пояс фиксирован, чтобы даты в выводе не зависели от настроек сервера
SET TimeZone = 'UTC';
CREATE EXTENSION IF NOT EXISTS pageinspect;

-- демо-таблица заказов: 1 млн строк, 1000 клиентов, детерминированные данные
DROP TABLE IF EXISTS orders;
CREATE TABLE orders (
    id          bigint PRIMARY KEY,           -- PRIMARY KEY сразу создаёт B-tree индекс orders_pkey
    customer_id int         NOT NULL,
    created_at  timestamptz NOT NULL,
    amount      numeric(10,2) NOT NULL
);
SELECT setseed(0.42);
INSERT INTO orders
SELECT g,
       (g % 1000) + 1,
       timestamptz '2026-01-01' + g * interval '30 seconds',
       round((random() * 10000)::numeric, 2)
FROM generate_series(1, 1000000) AS g;
VACUUM ANALYZE orders;

-- метастраница: где корень и сколько уровней над листьями
SELECT root, level, fastroot, fastlevel FROM bt_metap('orders_pkey');

-- сколько всего страниц в индексе и сколько из них листья (type = 'l')
SELECT type, count(*) AS pages
FROM bt_multi_page_stats('orders_pkey', 1, -1)
GROUP BY type ORDER BY type;

-- корень: тип 'r', сколько ссылок вниз (downlinks) он держит
SELECT blkno, type, live_items, avg_item_size, free_size, btpo_level
FROM bt_page_stats('orders_pkey', (SELECT root::bigint FROM bt_metap('orders_pkey')));

-- первые записи корня: ключ-разделитель и ссылка на страницу уровня ниже
SELECT itemoffset, ctid, data
FROM bt_page_items('orders_pkey', (SELECT root::bigint FROM bt_metap('orders_pkey')))
LIMIT 4;

-- первый лист: соседи слева и справа (двусвязный список листьев), число записей
SELECT blkno, type, live_items, btpo_prev, btpo_next, btpo_level
FROM bt_page_stats('orders_pkey', 1);

-- записи листа: item 1 это high key (верхняя граница страницы), дальше ключи и ctid строк таблицы
SELECT itemoffset, ctid, data
FROM bt_page_items('orders_pkey', 1)
LIMIT 4;

-- дедупликация: один и тот же индекс по customer_id с ней и без неё
CREATE INDEX orders_customer_dedup   ON orders (customer_id);
CREATE INDEX orders_customer_nodedup ON orders (customer_id) WITH (deduplicate_items = off);
SELECT indexrelid::regclass AS index_name,
       pg_size_pretty(pg_relation_size(indexrelid)) AS size
FROM pg_index
WHERE indrelid = 'orders'::regclass
ORDER BY pg_relation_size(indexrelid);
