<!-- Docker Compose v2, Python 3.12, kafka-python==2.2.15; образы apache/kafka:4.3.2, apache/spark:4.2.1, cassandra:5.0; Spark-задание тянет Maven-пакеты при запуске -->
# RUNBOOK: потоковый конвейер Kafka, Spark Structured Streaming, Cassandra

## Окружение

- Docker с Compose v2, свободно не менее 10 ГБ памяти под три контейнера (kafka 2 ГБ, cassandra 4 ГБ, spark 4 ГБ).
- Python 3.12 на хосте.
- Доступ в интернет: контейнер spark при первом запуске скачивает Maven-пакеты.
- Ключей и переменных окружения не нужно. Порты открыты только на 127.0.0.1: 9092 (Kafka) и 9042 (Cassandra).

Данные синтетические: генератор имитирует позиции ТС, это не данные портала Санкт-Петербурга.

## Шаг 1. Зависимости генератора

Создаём venv и ставим пакет с точной версией.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

В выводе строка `Successfully installed kafka-python-2.2.15`. Шаг прошёл, если `.venv/bin/pip show kafka-python` печатает эту версию.

## Шаг 2. Стенд

```bash
docker compose up -d --wait
docker compose ps
```

В выводе три сервиса kafka, cassandra, spark в состоянии healthy. Шаг прошёл, если команда вернула 0. Cassandra стартует около минуты.

## Шаг 3. Версии

```bash
.venv/bin/python 01_versions.py
```

В выводе версии из контейнеров: `java -version`, `spark-submit`, `kafka-topics --version`, `cqlsh`, `nodetool`. Шаг прошёл при коде 0. Если в образе spark нет python3, скрипт упадёт с причиной.

## Шаг 4. Топик и схема

```bash
.venv/bin/python 02_schema.py
```

В выводе описание топика `vehicle_positions` с одним разделом и список таблиц `vehicle_last`, `segment_metrics`. Шаг прошёл при строке `топик и таблицы готовы`.

## Шаг 5. Генератор

```bash
.venv/bin/python 03_generate.py
```

В выводе число отправленных сообщений, уникальных и повторов, число грубых скачков GPS и объём значений в читаемых единицах. Шаг прошёл, если отправлено больше, чем уникальных, и появился файл `data/produced.json`.

## Шаг 6. Spark Structured Streaming

```bash
.venv/bin/python 04_stream_job.py
```

В выводе строки `JOB batch=...` по каждому микропакету и итог: прочитано до дедупликации, после `dropDuplicates`, доли сопоставленных, низкой уверенности и вне маршрута. Шаг прошёл, если число строк после дедупликации равно числу уникальных из шага 5 и код 0. Первый запуск долгий из-за загрузки пакетов.

## Шаг 7. Проверка таблиц Cassandra

```bash
.venv/bin/python 05_verify.py
```

В выводе содержимое `vehicle_last` и `segment_metrics`. Шаг прошёл при строке `таблицы согласованы с выводом задания`: сумма `n_positions` равна числу сопоставленных позиций.

## Шаг 8. Перезапуск с checkpoint

```bash
.venv/bin/python 06_restart_state.py
```

Скрипт дописывает два новых тика и повторы уже обработанных событий, затем снова запускает то же задание с тем же checkpoint. В выводе: прочитано равно отправленному, после дедупликации только новые события. Шаг прошёл при строке `перезапуск с checkpoint согласован`.

## Шаг 9. Остановка

```bash
docker compose down -v
```

Контейнеры и тома удалены.

## Если не так

- `docker compose up --wait` долго ждёт cassandra: подождите ещё минуту и проверьте `docker compose logs cassandra`. Нехватка памяти на хосте убивает контейнер.
- Шаг 3 пишет, что нет python3 в образе spark: образ `apache/spark:4.2.1` без Python не запускает PySpark-задание. Нужен образ того же Spark с Python.
- Шаг 6 падает на этапе `--packages` с `unresolved dependency`: нет доступа к Maven Central из контейнера.
- Шаг 6 падает с `NoSuchMethodError` или `ClassNotFoundException` из `com.datastax`: коннектор spark-cassandra-connector не подошёл к версии Spark. На стенде связка 3.5.1 со Spark 4.2.1 отработала, но документацией коннектора она не подтверждена. При другой версии Spark подберите коннектор под неё.
- Шаг 5 пишет, что брокер недоступен: проверьте, что порт 127.0.0.1:9092 не занят другим процессом.
- Шаги 6 или 8 сообщают о несовпадении числа строк после дедупликации: топик содержит данные прошлого прогона. Запустите `docker compose down -v` и повторите с шага 2.
