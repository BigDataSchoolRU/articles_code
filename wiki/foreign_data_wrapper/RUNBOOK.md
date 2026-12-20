# FDW PostgreSQL: стенд postgres_fdw на двух серверах

Два контейнера PostgreSQL. На `remote` лежат данные: схема `sales`, 200 000 заказов и 1 000 клиентов. На `local` создаются foreign tables, через которые эти данные читаются. Демо проходит по трём темам: из каких объектов каталога состоит FDW, какая часть запроса уходит на удалённый сервер (pushdown) и как опции `fetch_size`, `batch_size`, `use_remote_estimate` меняют SQL, который приходит на remote.

Ожидаемые результаты ниже взяты из документации postgres_fdw. Точные числа и формат строк могут отличаться между версиями: верьте своему выводу.

## Окружение

- Docker Engine с Docker Compose v2. Флаг `--wait` нужен в `docker compose up`.
- Образ `postgres:18.1`. Перед запуском проверьте, что тег есть на Docker Hub и подходит вам по release notes PostgreSQL. При смене тега поменяйте его в обоих сервисах `compose.yaml`.
- Свободные порты `127.0.0.1:55432` (local) и `127.0.0.1:55433` (remote). Наружу ничего не публикуется.
- Около 2 ГБ свободной памяти: `mem_limit` 1 ГБ на каждый контейнер.
- Bash. Локальный psql не нужен, все запросы выполняются внутри контейнеров.

В стенде нет паролей: оба сервера работают с `POSTGRES_HOST_AUTH_METHOD=trust`. Для учебного стенда на localhost это нормально, для любой другой среды нет.

Все команды выполняются из папки с `compose.yaml`.

## Шаг 1. Поднять стенд

```bash
docker compose -p wiki-foreign_data_wrapper up -d --wait
docker compose -p wiki-foreign_data_wrapper ps
```

Ожидается, что оба сервиса, `local` и `remote`, будут в статусе `running (healthy)`. Healthcheck у `remote` идёт по TCP, поэтому статус healthy появится только после загрузки `remote_init.sql`.

Как понять, что шаг прошёл: `up` завершился с кодом 0, и следующая команда выводит `200000`.

```bash
docker compose -p wiki-foreign_data_wrapper exec -T remote \
  psql -U postgres -d shop -XAtc 'SELECT count(*) FROM sales.orders;'
```

## Шаг 2. Цепочка объектов: wrapper, server, user mapping, foreign table

```bash
docker compose -p wiki-foreign_data_wrapper exec -T local \
  psql -U postgres -d postgres -X -v ON_ERROR_STOP=1 < 01_catalog_chain.sql
```

Что должно быть в выводе:

- `postgres_fdw` с handler `postgres_fdw_handler` и validator `postgres_fdw_validator`;
- сервер `shop_remote` с опциями `{host=remote,port=5432,dbname=shop}`;
- user mapping для `postgres` с `{user=postgres}`;
- две foreign tables, `shop.customers` и `shop.orders`, с `relkind = f` и `relfilenode = 0`. Локального файла данных у них нет;
- колонки, которые `IMPORT FOREIGN SCHEMA` взял с remote;
- `orders_on_remote` равно `200000`.

Как понять, что шаг прошёл: psql завершился без `ERROR`, и последний запрос вернул 200000.

## Шаг 3. Pushdown и строка Remote SQL

```bash
docker compose -p wiki-foreign_data_wrapper exec -T local \
  psql -U postgres -d postgres -X -v ON_ERROR_STOP=1 < 02_pushdown_explain.sql
```

Что должно быть в выводе:

1. **Фильтр и агрегат.** В плане `Foreign Scan`. В строке `Remote SQL` есть и `WHERE ((amount > 900::numeric))`, и `GROUP BY`. В `actual rows` около 100 строк, по одной на группу, а не 20 000 исходных.
2. **Volatile-функция.** Условие `amount > 900` остаётся в `Remote SQL`. Условие `random() < 0.5` выполняется локально и показано строкой `Filter:` над `Foreign Scan`. Там же видно `Rows Removed by Filter`. `count(*)` тоже считается локально, в узле `Aggregate`.
3. **Join.** Обе таблицы с одного сервера и под одним user mapping, поэтому соединение уходит на remote: в `Remote SQL` есть `JOIN`.

Как понять, что шаг прошёл: во всех трёх планах есть строка `Remote SQL`, и во втором плане `random()` в неё не попал.

## Шаг 4. Опции postgres_fdw и оценки планировщика

```bash
bash 03_options_and_estimates.sh
```

Скрипт создаёт отдельный сервер `opt_remote` без опций производительности. Затем он по очереди включает опции и после каждой показывает, какой SQL пришёл на remote: на `remote` включён `log_statement=all`.

Что должно быть в выводе:

- **Секция 1.** В `srvoptions` только `host`, `port`, `dbname`. Значений по умолчанию в каталоге нет.
- **Секция 1a.** Размер `sales.orders` на remote в читаемом виде, например `xx MB`, рядом размер в байтах. У `opt.orders` `relkind = f` и `relfilenode = 0`.
- **Секции 2 и 2a.** Строки вида `N FETCH <размер> FROM c1`. Первое число в секции 2 и есть фактический `fetch_size` по умолчанию на вашей версии. В секции 2a размер станет 500, а FETCH-команд будет меньше.
- **Секции 3 и 3a.** Число выполнений INSERT на remote для 10 строк. Без опции ожидается построчная вставка, то есть `batch_size` по умолчанию 1. С `batch_size = 5` выполнений станет меньше, а в `VALUES` появится несколько наборов параметров.
- **Секции 4–4c.** Оценка `rows=` в плане до `ANALYZE`, после `ANALYZE` и с `use_remote_estimate`. Фактически строк 200. После `ANALYZE` или с `use_remote_estimate` оценка должна заметно приблизиться к 200. В секции 4b видны запросы `EXPLAIN`, которые local отправил на remote.

Как понять, что шаг прошёл: скрипт завершился с кодом 0 (`echo $?`), а в секциях 2, 3 и 4b есть строки из лога remote.

## Шаг 5. Убрать стенд

```bash
docker compose -p wiki-foreign_data_wrapper down -v
```

Ожидается, что оба контейнера и их тома будут удалены. Следующий `up` загрузит данные заново.

## Если не так

- **`up --wait` висит или падает на `remote`.** Посмотрите `docker compose -p wiki-foreign_data_wrapper logs remote`. Чаще всего это ошибка в `remote_init.sql` или нехватка памяти. Если вы уже поднимали стенд, сделайте `down -v`: init-скрипт выполняется только на пустом томе.
- **`Permission denied` на `01_remote_init.sql` в логе `remote`.** Init-скрипты образ выполняет от пользователя `postgres`, и он не может прочитать файл с правами хоста вроде `600`. Поэтому в `compose.yaml` файл монтируется в `/seed` и при старте копируется с правами `0644`. Если вы вернули прямое монтирование в `/docker-entrypoint-initdb.d`, выполните `chmod a+r remote_init.sql` и `down -v`.
- **`port is already allocated`.** Порт 55432 или 55433 занят. Поменяйте левую часть `127.0.0.1:<порт>:5432` в `compose.yaml`. Сами демо ходят в контейнеры через `docker compose exec`, так что от портов они не зависят.
- **`manifest unknown` для образа.** Такого тега нет. Выберите существующий тег `postgres:<major>.<minor>` и поменяйте его в обоих сервисах.
- **`could not connect to server "shop_remote"` в шаге 2.** Контейнер `remote` не в статусе healthy, или вы поменяли имя сервиса. В опции `host` должно быть имя сервиса из `compose.yaml`.
- **`password is required` или `Non-superuser cannot connect if the server does not request a password`.** Вы запускаете демо не от суперпользователя `postgres`. postgres_fdw требует пароль от обычных пользователей, поэтому используйте `-U postgres` или добавьте пароль в user mapping в своей среде.
- **В шаге 3 `Remote SQL` без `GROUP BY`.** Проверьте версию и что запрос не меняли. Агрегат уходит на remote только при безопасных для pushdown выражениях.
- **В шаге 4 пустые секции с FETCH или INSERT.** Лог remote не успел записаться или `log_statement` не включён. Проверьте `entrypoint` сервиса `remote` в `compose.yaml` и перезапустите шаг.
- **`server "opt_remote" ... option "fetch_size" provided more than once`.** Сервер остался от прошлого запуска с ошибкой. Скрипт пересоздаёт его в начале, просто запустите шаг 4 ещё раз.
