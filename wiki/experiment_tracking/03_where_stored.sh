#!/usr/bin/env bash
# PostgreSQL 16.4 + MLflow 3.1.0 · SQL к таблицам backend store по схеме MLflow (experiments, runs, params, metrics); вывод в статью берётся только из прогона стенда
# Показывает, куда физически легли записи: метаданные в PostgreSQL, файлы в томе сервера.
set -u
cd "$(dirname "$0")" || exit 1
P="docker compose -p wiki-experiment_tracking"
rc=0

sql() {
  $P exec -T postgres psql -U mlflow -d mlflow -P pager=off -c "$1" || rc=$?
}

echo "== Прогоны и куда указывают их артефакты"
sql "SELECT e.name AS experiment, r.name AS run_name, r.status, r.artifact_uri
     FROM runs r JOIN experiments e USING (experiment_id)
     WHERE e.name = 'wiki-experiment-tracking'
     ORDER BY r.start_time;"

echo "== Параметры: одна строка на (run, key)"
sql "SELECT r.name AS run_name, p.key, p.value
     FROM params p JOIN runs r USING (run_uuid)
     ORDER BY r.name, p.key;"

echo "== Метрики: каждая точка ряда это отдельная строка (step)"
sql "SELECT r.name AS run_name, m.key, count(*) AS points,
            min(m.step) AS first_step, max(m.step) AS last_step,
            round(min(m.value)::numeric, 2) AS best_value
     FROM metrics m JOIN runs r USING (run_uuid)
     GROUP BY r.name, m.key ORDER BY r.name, m.key;"

echo "== Объём таблиц хранилища метаданных"
sql "SELECT relname AS table_name,
            pg_size_pretty(pg_total_relation_size(relid)) AS total_size
     FROM pg_stat_user_tables
     WHERE relname IN ('experiments','runs','params','metrics','latest_metrics','tags')
     ORDER BY pg_total_relation_size(relid) DESC;"

echo "== Хранилище артефактов: файлы в томе /mlartifacts (размеры du -h, шаг 1024)"
$P exec -T mlflow sh -c 'cd /mlartifacts && du -ah . | sort -k2 | head -60 && echo "итого:" && du -sh .' || rc=$?

exit "$rc"
