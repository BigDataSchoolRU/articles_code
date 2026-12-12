-- postgres:17.2 + pageinspect; написано по документации PostgreSQL 17 (btree, pageinspect), прогон ещё не выполнялся, цифры в выводе не проверены
\timing off
CREATE EXTENSION IF NOT EXISTS pageinspect;
DROP TABLE IF EXISTS keys_demo;

-- Индексы создаём ДО загрузки: тогда каждая строка проходит обычную вставку в дерево
-- и мы видим реальные page split. CREATE INDEX по готовой таблице строит дерево
-- из отсортированного потока и заполнил бы оба индекса одинаково плотно.
CREATE TABLE keys_demo (id bigint, u uuid);
CREATE INDEX keys_demo_id_idx ON keys_demo (id);
CREATE INDEX keys_demo_u_idx  ON keys_demo (u);

-- Монотонный ключ всегда попадает в самую правую листовую страницу,
-- UUID v4 падает в случайный лист и делит страницы посередине.
INSERT INTO keys_demo SELECT g, gen_random_uuid() FROM generate_series(1, 1000000) g;
VACUUM ANALYZE keys_demo;

\echo '== Размер индексов: монотонный bigint против uuid v4'
SELECT c.relname,
       pg_size_pretty(pg_relation_size(c.oid)) AS size,
       pg_relation_size(c.oid) / 8192 AS pages
FROM pg_class c
WHERE c.relname IN ('keys_demo_id_idx', 'keys_demo_u_idx');

\echo '== Метастраница: номер корневой страницы и высота дерева (level корня)'
SELECT 'keys_demo_id_idx' AS idx, root, level FROM bt_metap('keys_demo_id_idx')
UNION ALL
SELECT 'keys_demo_u_idx', root, level FROM bt_metap('keys_demo_u_idx');

\echo '== Корень: сколько ссылок на страницы уровнем ниже'
SELECT live_items, btpo_level FROM bt_page_stats('keys_demo_id_idx', (SELECT root::bigint FROM bt_metap('keys_demo_id_idx')));

\echo '== Заполнение листьев: средний процент занятого места (type l = leaf)'
SELECT 'keys_demo_id_idx' AS idx, count(*) AS leaf_pages,
       round(avg(100.0 * (page_size - free_size) / page_size), 1) AS avg_fill_pct
FROM bt_multi_page_stats('keys_demo_id_idx', 1, -1) WHERE type = 'l'
UNION ALL
SELECT 'keys_demo_u_idx', count(*),
       round(avg(100.0 * (page_size - free_size) / page_size), 1)
FROM bt_multi_page_stats('keys_demo_u_idx', 1, -1) WHERE type = 'l';

\echo '== Точечный поиск: спуск от корня до листа, читается height+1 страниц индекса'
EXPLAIN (ANALYZE, BUFFERS, COSTS OFF) SELECT * FROM keys_demo WHERE id = 500000;

\echo '== Range scan: один спуск, затем проход по соседним листьям вправо'
EXPLAIN (ANALYZE, BUFFERS, COSTS OFF) SELECT count(*) FROM keys_demo WHERE id BETWEEN 100000 AND 110000;
