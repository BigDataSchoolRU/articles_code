-- pin: postgres:18.1, postgres_fdw из contrib того же образа. Происхождение: проверено прогоном на стенде 2026-12-19.
-- Запуск: на сервере local, psql -U postgres -d postgres -X -v ON_ERROR_STOP=1 < 01_catalog_chain.sql
-- Показывает цепочку объектов каталога: wrapper -> server -> user mapping -> foreign table.
\set ON_ERROR_STOP on

-- Шаг 1. Обёртка (wrapper). Расширение регистрирует FDW postgres_fdw: handler с callbacks и validator опций.
CREATE EXTENSION IF NOT EXISTS postgres_fdw;

-- Шаг 2. Сервер: куда подключаться. Здесь только адрес и база, без учётных данных.
CREATE SERVER IF NOT EXISTS shop_remote
    FOREIGN DATA WRAPPER postgres_fdw
    OPTIONS (host 'remote', port '5432', dbname 'shop');

-- Шаг 3. User mapping: под каким пользователем ходить на сервер.
-- Пароля нет, потому что remote в стенде на trust; в реальной системе здесь опция password.
CREATE USER MAPPING IF NOT EXISTS FOR CURRENT_USER
    SERVER shop_remote
    OPTIONS (user 'postgres');

-- Шаг 4. Foreign tables. IMPORT FOREIGN SCHEMA читает определения таблиц с remote
-- и создаёт локальные описания. Пересоздаём схему, чтобы файл можно было запускать повторно.
DROP SCHEMA IF EXISTS shop CASCADE;
CREATE SCHEMA shop;
IMPORT FOREIGN SCHEMA sales LIMIT TO (orders, customers)
    FROM SERVER shop_remote INTO shop;

\echo '== wrapper: handler и validator'
SELECT fdwname,
       fdwhandler::regproc   AS handler,
       fdwvalidator::regproc AS validator
FROM pg_foreign_data_wrapper;

\echo '== server: опции подключения'
SELECT srvname, srvoptions
FROM pg_foreign_server
WHERE srvname = 'shop_remote';

\echo '== user mapping'
SELECT srvname, usename, umoptions
FROM pg_user_mappings
WHERE srvname = 'shop_remote';

\echo '== foreign tables: relkind f, локального файла данных нет (relfilenode 0)'
SELECT c.oid::regclass AS foreign_table,
       c.relkind,
       c.relfilenode,
       s.srvname,
       ft.ftoptions
FROM pg_foreign_table ft
JOIN pg_class          c ON c.oid = ft.ftrelid
JOIN pg_foreign_server s ON s.oid = ft.ftserver
WHERE s.srvname = 'shop_remote'
ORDER BY 1;

\echo '== колонки, которые IMPORT FOREIGN SCHEMA взял с remote'
SELECT table_name, column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'shop'
ORDER BY table_name, ordinal_position;

\echo '== чтение идёт с remote при каждом запросе'
SELECT count(*) AS orders_on_remote FROM shop.orders;
