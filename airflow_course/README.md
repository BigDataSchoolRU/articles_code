# Код к курсу Apache Airflow

Одна папка на урок, `all_dags/` содержит DAG всех уроков вместе. У урока 9 свой README и отдельный стенд.

## Отличия от текста статей

Здесь код исправлен, в статьях пока напечатан прежний вариант. Исправления проверены чтением и разбором
синтаксиса, на стенде не запускались.

- Урок 4, `all_dags/postgres_to_s3.py`: дата подставляется в имя файла внутри функции. Airflow не раскрывает
  `{{ ds }}` в обычной переменной Python, и файл попадал в бакет с именем `users_export_{{ ds }}.csv`.
  Сенсор урока 5 такой файл не находил.
- Урок 7, `article07/07_dask_yandex.py`: убран остаток второй версии функции после `return`, из-за него файл
  не разбирался. Подсчёт и запись отчёта в S3 идут внутри задачи Dask.
- Урок 7, `article07/07_dockerfile.dask-s3fs`: копируется `07_requirements-dask.txt`, под этим именем файл лежит
  в папке. Сборка: `docker build -t dask-s3fs:2023.12.1 -f 07_dockerfile.dask-s3fs .`
- Урок 8, `article08/08_kafka_custom_sensor.py`: `AwaitMessageTriggerFunctionSensor` импортируется из
  `airflow.providers.apache.kafka.sensors.kafka` и получает обязательный `event_triggered_function`.
  У DAG свой `dag_id`, чтобы он не спорил с `08_kafka_event_driven.py`.
- Урок 8, `article08/docker-compose.yaml`: раньше в файле лежал код DAG, теперь стенд урока, тот же, что в
  `08_docker-compose_kafka.yaml`.
