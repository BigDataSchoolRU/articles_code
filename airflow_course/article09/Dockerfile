# Airflow 2.8.1, airflow-clickhouse-plugin 1.3.0
FROM apache/airflow:2.8.1-python3.10

# clickhouse-driver ставится как зависимость плагина. Файл ограничений не даёт pip обновить сам Airflow
RUN pip install --no-cache-dir "airflow-clickhouse-plugin==1.3.0" \
    --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-2.8.1/constraints-3.10.txt"
