# Airflow 2.8.1, airflow-clickhouse-plugin 1.3.0, ClickHouse 26.8
from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow_clickhouse_plugin.hooks.clickhouse import ClickHouseHook
from airflow.providers.amazon.aws.hooks.s3 import S3Hook
from datetime import date, datetime
import io
import csv

def load_data_to_clickhouse(**context):
    # 1. Читаем данные из S3
    s3_hook = S3Hook(aws_conn_id="minio_s3")
    bucket = "airflow-bucket"
    key = "users_export_2023-01-01.csv" # В реальности используйте шаблоны {{ ds }}

    # Скачиваем файл в память (для больших файлов лучше стримить или качать на диск!)
    obj = s3_hook.get_key(key, bucket)
    file_content = obj.get()['Body'].read().decode('utf-8')

    # Парсим CSV в список кортежей
    # ClickHouse драйвер ждет список: [(date, name, count), (date, name, count)]
    data = []
    reader = csv.DictReader(io.StringIO(file_content))
    for row in reader:
        data.append((
            date.fromisoformat(row['date']), # Колонка Date ждёт объект date, строку драйвер не примет
            row['name'],
            int(row.get('count') or 1) # Защита от пустых значений
        ))

    print(f"Подготовлено {len(data)} строк для вставки.")

    # 2. Вставляем в ClickHouse
    # Используем execute с параметром params для bulk-вставки
    ch_hook = ClickHouseHook(clickhouse_conn_id="my_clickhouse")

    sql = "INSERT INTO user_stats (date, name, count) VALUES"

    # Магия clickhouse-driver: мы передаем список данных вторым аргументом.
    # Драйвер сам разобьет это на блоки и отправит бинарным потоком.
    # Это В РАЗЫ быстрее, чем циклы INSERT.
    ch_hook.execute(sql, data)

    print("Вставка завершена.")

with DAG(
    dag_id="s3_to_clickhouse_loader",
    start_date=datetime(2023, 1, 1),
    schedule=None,
    catchup=False
) as dag:

    # 0. Создаем таблицу (лучше вынести в отдельный скрипт миграций, но для теста сойдет)
    create_table = PythonOperator(
        task_id="init_table",
        python_callable=lambda: ClickHouseHook(clickhouse_conn_id="my_clickhouse").execute(
            "CREATE TABLE IF NOT EXISTS user_stats (date Date, name String, count UInt32) ENGINE = MergeTree() ORDER BY date"
        )
    )

    # 1. Грузим данные
    load_task = PythonOperator(
        task_id="load_from_s3",
        python_callable=load_data_to_clickhouse
    )

    create_table >> load_task
