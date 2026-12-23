# Урок 9. Загрузка данных из S3 в ClickHouse через Airflow

Код к статье [«Загрузка данных в ClickHouse через Airflow: быстрый ETL и батчинг»](https://bigdataschool.ru/blog/news/airflow-clickhouse-etl-batch-loading/). Стенд самостоятельный: Airflow 2.8.1, ClickHouse 26.8 и S3-совместимое хранилище SeaweedFS 4.48. Прогнан 23.12.2026.

## Состав

- `dags/s3_to_clickhouse.py`: DAG `s3_to_clickhouse_loader`, читает CSV из S3 и вставляет его в таблицу `user_stats` одним батчем.
- `docker-compose.yaml`: стенд, подключения `my_clickhouse` и `minio_s3` уже настроены.
- `Dockerfile`: Airflow с плагином `airflow-clickhouse-plugin`.
- `data/users_export_2023-01-01.csv`: пример данных, три строки.

## Запуск

Нужны Docker с Compose v2 и свободные порты 8080, 8123, 8333 и 9000. Если запущен стенд урока 4, остановите его: MinIO тоже занимает порт 9000.

1. Соберите и поднимите стенд:

   ```bash
   docker compose up -d --build --wait
   ```

2. Создайте бакет и положите в него файл:

   ```bash
   curl -X PUT http://127.0.0.1:8333/airflow-bucket
   curl -T data/users_export_2023-01-01.csv http://127.0.0.1:8333/airflow-bucket/users_export_2023-01-01.csv
   ```

3. Запустите DAG:

   ```bash
   docker compose exec airflow airflow dags test s3_to_clickhouse_loader 2023-01-01
   ```

   В логе будет «Подготовлено 3 строк для вставки» и «Вставка завершена».

4. Проверьте таблицу:

   ```bash
   docker compose exec clickhouse clickhouse-client -q "SELECT * FROM user_stats ORDER BY name"
   ```

   Ожидается три строки: Анна 3, Борис 1, Вера 7. Повторный запуск DAG добавит их ещё раз: `MergeTree` не проверяет уникальность, об этом написано в статье.

Веб-интерфейс открывается на http://127.0.0.1:8080, логин `admin`, пароль покажет команда:

```bash
docker compose exec airflow cat /opt/airflow/standalone_admin_password.txt
```

Остановить стенд и удалить данные: `docker compose down -v`.

## Отличия от текста статьи

- Дата из CSV преобразуется через `date.fromisoformat`. Со строкой драйвер останавливается с ошибкой `'str' object has no attribute 'year'`.
- Ставится пакет `airflow-clickhouse-plugin`: из него импортируется `ClickHouseHook`. Пакета `apache-airflow-providers-clickhouse` в PyPI нет.
- Вместо MinIO взят SeaweedFS, вместо `latest` указаны версии образов.
- В ClickHouse задано `CLICKHOUSE_SKIP_USER_SETUP`, чтобы пользователь `default` без пароля мог войти по сети. Годится только для учебного стенда на своём компьютере.
