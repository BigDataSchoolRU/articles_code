#!/usr/bin/env bash
# PostgreSQL 18.4 (psql 18.4), прогнано на стенде 2026-12-12
# Создаёт демо-базу b_tree_demo и прогоняет оба SQL-файла с выводом запросов (-e)
set -uo pipefail
cd "$(dirname "$0")" || exit 1

DB="${DB:-b_tree_demo}"
PSQL="psql -X -v ON_ERROR_STOP=1 -P pager=off"

# база пересоздаётся при каждом запуске, чтобы результат был воспроизводимым
dropdb --if-exists "$DB"
createdb "$DB"

echo "=== btree_structure.sql ==="
$PSQL -d "$DB" -e -f btree_structure.sql || exit 1

echo
echo "=== btree_explain.sql ==="
$PSQL -d "$DB" -e -f btree_explain.sql || exit 1
