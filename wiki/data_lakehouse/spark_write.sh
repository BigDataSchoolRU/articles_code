#!/usr/bin/env bash
# Spark 4.0.4 + iceberg-spark-runtime-4.0_2.13 1.10.1. Вывод ниже получен прогоном стенда 11.12.2026.
# Шаг 1: Spark создаёт таблицу Iceberg через REST catalog и делает две вставки, то есть два снапшота
set -u
cd "$(dirname "$0")"
docker compose -p wiki-data_lakehouse exec -T spark /opt/spark/bin/spark-sql \
  --jars /opt/extra-jars/iceberg-spark-runtime-4.0_2.13-1.10.1.jar,/opt/extra-jars/iceberg-aws-bundle-1.10.1.jar \
  --conf spark.sql.extensions=org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions \
  --conf spark.sql.catalog.lh=org.apache.iceberg.spark.SparkCatalog \
  --conf spark.sql.catalog.lh.type=rest \
  --conf spark.sql.catalog.lh.uri=http://iceberg-rest:8181 \
  --conf spark.sql.catalog.lh.warehouse=s3://warehouse/ \
  --conf spark.sql.catalog.lh.io-impl=org.apache.iceberg.aws.s3.S3FileIO \
  --conf spark.sql.catalog.lh.s3.endpoint=http://seaweedfs:8333 \
  --conf spark.sql.catalog.lh.s3.path-style-access=true \
  --conf spark.ui.enabled=false \
  -e "
CREATE NAMESPACE IF NOT EXISTS lh.demo;
CREATE TABLE IF NOT EXISTS lh.demo.events (id BIGINT, kind STRING) USING iceberg;
-- каждая вставка: новые Parquet-файлы в data/ и новый снапшот в metadata/
INSERT INTO lh.demo.events VALUES (1, 'click'), (2, 'view');
INSERT INTO lh.demo.events VALUES (3, 'buy');
SELECT count(*) AS rows_after_two_inserts FROM lh.demo.events;
SELECT snapshot_id, operation FROM lh.demo.events.snapshots ORDER BY committed_at;
"
