#!/bin/bash
# pin: postgres:18.1, postgres_fdw из contrib того же образа, Docker Compose v2; происхождение: составлено по docs/current (postgres-fdw.html), значения по умолчанию снимаются этим прогоном, не берутся из памяти
# Запуск: bash 03_options_and_estimates.sh (стенд из compose.yaml уже поднят).
# Опции fetch_size, batch_size, use_remote_estimate, которые не заданы явно, в каталоге не видны.
# Их фактическое действие видно по SQL, который приходит на remote (log_statement=all в compose.yaml).
set -u

DIR="$(cd "$(dirname "$0")" && pwd)"
DC=(docker compose -p wiki-foreign_data_wrapper -f "$DIR/compose.yaml")

local_sql()  { "${DC[@]}" exec -T local  psql -U postgres -d postgres -X -q -v ON_ERROR_STOP=1 "$@"; }
remote_sql() { "${DC[@]}" exec -T remote psql -U postgres -d shop     -X -q -v ON_ERROR_STOP=1 "$@"; }

# Отметка в логе remote: число строк лога сейчас; дальше смотрим только новые строки
log_mark()  { "${DC[@]}" logs --no-log-prefix remote 2>&1 | wc -l; }
log_since() { "${DC[@]}" logs --no-log-prefix remote 2>&1 | tail -n +"$(( $1 + 1 ))" | grep -E "$2"; }

rc=0

echo '== 0. отдельный сервер opt_remote без опций производительности'
local_sql <<'SQL' || exit 1
CREATE EXTENSION IF NOT EXISTS postgres_fdw;
DROP SERVER IF EXISTS opt_remote CASCADE;
CREATE SERVER opt_remote FOREIGN DATA WRAPPER postgres_fdw
    OPTIONS (host 'remote', port '5432', dbname 'shop');
CREATE USER MAPPING FOR CURRENT_USER SERVER opt_remote OPTIONS (user 'postgres');
CREATE SCHEMA IF NOT EXISTS opt;
CREATE FOREIGN TABLE opt.orders (
    id bigint, customer_id int, amount numeric(10,2), created_at timestamptz
) SERVER opt_remote OPTIONS (schema_name 'sales', table_name 'orders');
CREATE FOREIGN TABLE opt.inbox (
    id bigint, note text
) SERVER opt_remote OPTIONS (schema_name 'sales', table_name 'orders_inbox');
SQL

echo '== 1. в каталоге только то, что задано явно'
local_sql -c "SELECT srvname, srvoptions FROM pg_foreign_server WHERE srvname = 'opt_remote';" || rc=1

echo '== 1a. объём данных живёт на remote, у foreign table своего хранения нет'
remote_sql -c "SELECT pg_size_pretty(pg_total_relation_size('sales.orders')) AS remote_size,
                      pg_total_relation_size('sales.orders')                 AS remote_bytes;" || rc=1
local_sql -c "SELECT relname, relkind, relfilenode FROM pg_class WHERE oid = 'opt.orders'::regclass;" || rc=1

# --- fetch_size: postgres_fdw читает результат курсором порциями FETCH <N> ---
fetch_probe() {
    local mark
    mark=$(log_mark)
    local_sql -c "EXPLAIN (ANALYZE, VERBOSE, COSTS OFF, TIMING OFF, SUMMARY OFF)
                  SELECT id FROM opt.orders WHERE id <= 1000;" || rc=1
    sleep 1
    echo "-- FETCH-команды на remote (сколько раз, каким размером):"
    log_since "$mark" 'FETCH [0-9]+ FROM c[0-9]+' | grep -oE 'FETCH [0-9]+ FROM c[0-9]+' | sort | uniq -c
}

echo '== 2. fetch_size по умолчанию (опция не задана)'
fetch_probe
echo '== 2a. fetch_size = 500'
local_sql -c "ALTER SERVER opt_remote OPTIONS (ADD fetch_size '500');" || rc=1
fetch_probe

# --- batch_size: сколько строк уходит на remote в одном INSERT ---
insert_probe() {
    local mark
    remote_sql -c "TRUNCATE sales.orders_inbox;" || rc=1
    mark=$(log_mark)
    local_sql -c "INSERT INTO opt.inbox SELECT g, 'row ' || g FROM generate_series(1, 10) AS g;" || rc=1
    sleep 1
    echo "-- выполнений INSERT на remote для 10 строк: $(log_since "$mark" 'INSERT INTO sales.orders_inbox' | wc -l)"
    echo "-- пример команды (обрезано до 160 символов):"
    log_since "$mark" 'INSERT INTO sales.orders_inbox' | head -n 1 | cut -c1-160
}

echo '== 3. batch_size по умолчанию (опция не задана)'
insert_probe
echo '== 3a. batch_size = 5'
local_sql -c "ALTER SERVER opt_remote OPTIONS (ADD batch_size '5');" || rc=1
insert_probe

# --- оценки планировщика: без статистики, после ANALYZE, с use_remote_estimate ---
PLAN_Q="EXPLAIN SELECT * FROM opt.orders WHERE customer_id = 7;"

echo '== 4. оценка строк без локальной статистики (фактически строк 200)'
local_sql -c "$PLAN_Q" || rc=1

echo '== 4a. после ANALYZE foreign table: выборка с remote, статистика хранится локально'
local_sql -c "ANALYZE opt.orders;" -c "$PLAN_Q" || rc=1

echo '== 4b. use_remote_estimate = true: планировщик спрашивает EXPLAIN у remote'
local_sql -c "ALTER SERVER opt_remote OPTIONS (ADD use_remote_estimate 'true');" || rc=1
mark=$(log_mark)
local_sql -c "$PLAN_Q" || rc=1
sleep 1
echo "-- EXPLAIN-запросы, пришедшие на remote:"
log_since "$mark" 'statement: EXPLAIN' | cut -c1-160

echo '== 4c. факт'
local_sql -c "SELECT count(*) AS actual_rows FROM opt.orders WHERE customer_id = 7;" || rc=1

echo '== 5. итоговые опции сервера в каталоге'
local_sql -c "SELECT srvname, srvoptions FROM pg_foreign_server WHERE srvname = 'opt_remote';" || rc=1

exit "$rc"
