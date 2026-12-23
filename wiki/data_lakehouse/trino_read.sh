#!/usr/bin/env bash
# Trino 484, Iceberg connector через REST catalog. Вывод ниже получен прогоном стенда 11.12.2026.
# Шаг 3: другой движок читает ту же копию данных, ничего не копируя, и видит ту же историю снапшотов
set -u
cd "$(dirname "$0")"
docker compose -p wiki-data_lakehouse exec -T trino trino --output-format ALIGNED --execute "
SELECT * FROM iceberg.demo.events ORDER BY id;
SELECT snapshot_id, operation FROM iceberg.demo.\"events\$snapshots\" ORDER BY committed_at;
"
