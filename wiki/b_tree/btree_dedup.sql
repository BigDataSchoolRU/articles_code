-- postgres:17.2 + pageinspect; написано по документации PostgreSQL 17 (btree deduplication), прогон ещё не выполнялся, цифры в выводе не проверены
CREATE EXTENSION IF NOT EXISTS pageinspect;
DROP TABLE IF EXISTS dup_demo;

-- Всего 100 различных значений на 1 млн строк: много дубликатов ключа
CREATE TABLE dup_demo (grp int);
INSERT INTO dup_demo SELECT g % 100 FROM generate_series(1, 1000000) g;

-- Один и тот же столбец, два индекса: с дедупликацией (по умолчанию) и без
CREATE INDEX dup_on_idx  ON dup_demo (grp) WITH (deduplicate_items = on);
CREATE INDEX dup_off_idx ON dup_demo (grp) WITH (deduplicate_items = off);
VACUUM ANALYZE dup_demo;

\echo '== Размер: posting list хранит ключ один раз и массив TID'
SELECT relname, pg_size_pretty(pg_relation_size(oid)) AS size
FROM pg_class WHERE relname IN ('dup_on_idx', 'dup_off_idx');

\echo '== Первый лист: сколько кортежей являются posting list (tids не NULL)'
SELECT 'dup_on_idx' AS idx, count(*) AS items,
       count(*) FILTER (WHERE tids IS NOT NULL) AS posting_lists,
       max(cardinality(tids)) AS max_tids_in_item
FROM bt_page_items('dup_on_idx', 1)
UNION ALL
SELECT 'dup_off_idx', count(*),
       count(*) FILTER (WHERE tids IS NOT NULL),
       max(cardinality(tids))
FROM bt_page_items('dup_off_idx', 1);
