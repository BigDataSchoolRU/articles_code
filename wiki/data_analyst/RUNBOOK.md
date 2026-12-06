<!-- Docker Compose v2, postgres:16.4, python:3.12.5-slim; инструкция по брифу, вывод сверять с собственным прогоном -->
# Когортное удержание: SQL + pandas

## Окружение

- Docker Engine 24+ и Docker Compose v2 (`docker compose version`).
- Свободный порт 127.0.0.1:5432 и ~2 ГБ RAM (по 1 ГБ на контейнер).
- Доступ к Docker Hub и PyPI: контейнер python ставит psycopg 3.2.1 и pandas 2.2.2 при старте.
- Файлы: `compose.yaml`, `01_orders_seed.sql`, `02_cohort_retention.sql`, `03_retention_pivot.py` в одной папке.

Данные синтетические: механика запроса настоящая, цифры удержания нет.

## Шаг 1. Поднять стенд

```bash
docker compose -p wiki-data_analyst up -d --wait
```

В выводе оба сервиса `Healthy`. Проверка: `docker compose -p wiki-data_analyst ps` показывает `healthy` у postgres и python.

## Шаг 2. Создать таблицу заказов

```bash
docker compose -p wiki-data_analyst exec -T postgres \
  psql -U postgres -d shop -v ON_ERROR_STOP=1 -f /work/01_orders_seed.sql
```

В конце строка с `orders`, `users`, `first_day`, `last_day`: users = 600, first_day в январе 2024, last_day не позже июля 2024. Шаг прошёл, если код возврата 0 и users = 600.

## Шаг 3. Когортный запрос

```bash
docker compose -p wiki-data_analyst exec -T postgres \
  psql -U postgres -d shop -v ON_ERROR_STOP=1 -f /work/02_cohort_retention.sql
```

Таблица `cohort | month_n | users | retention`. У каждой когорты строка `month_n = 0` с `retention = 1.000`, дальше значения убывают. Самая поздняя когорта (2024-06-01) имеет меньше всего месяцев.

## Шаг 4. Pivot в pandas

```bash
docker compose -p wiki-data_analyst exec -T python python /work/03_retention_pivot.py
```

Треугольная таблица: строки = когорты, колонка `size`, колонки 0..6 в процентах, в колонке 0 везде 100.0, справа внизу прочерки. Последняя строка `Среднее удержание M1: ...`. Если assert не сработал и код 0, шаг прошёл.

## Шаг 5. Убрать стенд

```bash
docker compose -p wiki-data_analyst down -v
```

## Если не так

- `port is already allocated`: на 5432 уже работает PostgreSQL. Остановите его или поменяйте левую часть порта в `compose.yaml`.
- python долго не становится healthy: нет доступа к PyPI. Смотрите `docker compose -p wiki-data_analyst logs python`.
- `relation "orders" does not exist`: пропущен шаг 2.
- `AssertionError: месяц 0 должен быть 1.0`: запрос изменён так, что знаменатель берётся не из месяца 0; проверьте `ORDER BY month_n` в окне.
- Контейнер убит по памяти (`OOMKilled` в `docker inspect`): дайте Docker больше RAM.
