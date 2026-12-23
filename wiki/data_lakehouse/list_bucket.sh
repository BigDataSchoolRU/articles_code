#!/usr/bin/env bash
# SeaweedFS 4.48, weed shell fs.tree. Вывод ниже получен прогоном стенда 11.12.2026.
# Шаг 2: в бакете видно, что таблица это просто файлы: metadata/ (json, avro) отдельно от data/ (parquet)
set -u
cd "$(dirname "$0")"
echo 'fs.tree /buckets/warehouse/demo' | docker compose -p wiki-data_lakehouse exec -T seaweedfs weed shell -master=localhost:9333
