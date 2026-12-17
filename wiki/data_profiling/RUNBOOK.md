# RUNBOOK: профилирование таблицы в PostgreSQL и pandas

Поднимаем PostgreSQL с грязной таблицей на 200 000 строк, считаем профиль SQL-запросами, затем тот же профиль в pandas и сверяем результаты.

## Окружение

- Docker с Compose v2 (`docker compose version`), свободно около 1 ГБ памяти под контейнер.
- Python 3.10+ с модулем `venv`.
- Свободный порт 5432 на 127.0.0.1.
- Образ `postgres:16.4`, pandas 2.2.3, psycopg2-binary 2.9.10 (пины в `compose.yaml` и `requirements.txt`).

Файлы в одной папке: `compose.yaml`, `init.sql`, `profile.sql`, `profile_pandas.py`, `requirements.txt`.

## Шаг 1. Поднять PostgreSQL

```bash
docker compose -p wiki-data_profiling up -d --wait
```

В выводе сервис `postgres` в состоянии `Healthy`. Шаг прошёл, если команда завершилась с кодом 0.

## Шаг 2. Загрузить таблицу

`init.sql` создаёт таблицу `customers_raw` и детерминированно наполняет её 200 000 строк.

```bash
docker compose -p wiki-data_profiling exec -T postgres psql -U postgres -d profiling -v ON_ERROR_STOP=1 < init.sql
docker compose -p wiki-data_profiling exec -T postgres psql -U postgres -d profiling -c "SELECT count(*) FROM customers_raw"
```

Первая команда печатает `CREATE TABLE`, `INSERT 0 200000`, `ANALYZE`. Вторая выводит `200000`. Если число другое или есть `ERROR`, см. «Если не так».

## Шаг 3. Профиль в SQL

```bash
docker compose -p wiki-data_profiling exec -T postgres psql -U postgres -d profiling -v ON_ERROR_STOP=1 < profile.sql
```

В выводе восемь блоков `== 1.` … `== 8.`:

- в блоке 2 по `email` около 8% NULL, по `age` 1% NULL, по `country` пропуски тоже есть;
- в блоке 3 максимум `amount` равен 9999999.99, а среднее заметно выше медианы: это выброс;
- в блоке 3 у `age` минимум -1 и максимум 999;
- в блоке 6 `RU`, `ru` и `Russia` считаются разными значениями;
- в блоке 7 три формата дат вместо одного.

Шаг прошёл, если все блоки напечатаны и нет строк `ERROR`.

## Шаг 4. Профиль в pandas и сверка с SQL

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python profile_pandas.py
```

Скрипт печатает те же метрики и в конце блок «Сверка pandas и SQL». Шаг прошёл, если в каждой строке сверки стоит `OK`, а код возврата скрипта равен 0 (`echo $?`).

Почему совпадает: `df.isna()` и `nunique()` пропускают пустые значения так же, как `count(DISTINCT ...)` в SQL. Пустая строка `''` не NULL ни там, ни там, её показывает блок длин строк.

## Шаг 5. Остановить стенд

```bash
docker compose -p wiki-data_profiling down -v
```

Контейнер и том удалены.

## Если не так

- **Порт 5432 занят.** Остановите локальный PostgreSQL или поменяйте левую часть порта в `compose.yaml`, например `127.0.0.1:5433:5432`. Тогда передайте `PGPORT=5433` скрипту pandas.
- **В таблице 0 строк или её нет.** Выполните `docker compose -p wiki-data_profiling down -v`, поднимите заново и повторите шаг 2. Повторный запуск `init.sql` на уже созданной таблице даст `relation already exists`.
- **`up --wait` завершается ошибкой.** Посмотрите `docker compose -p wiki-data_profiling logs postgres`. Контейнеру нужен 1 ГБ памяти, при нехватке его убивает OOM.
- **`pip install` не может скачать пакеты.** Нужен доступ к PyPI или локальное зеркало.
- **`connection refused` в pandas-скрипте.** Контейнер не запущен или порт другой: проверьте `docker compose -p wiki-data_profiling ps`.
- **Строка сверки `MISMATCH`.** Значит, pandas и SQL считают данные по-разному, например из-за другой версии pandas. Сравните версии с пинами выше.
