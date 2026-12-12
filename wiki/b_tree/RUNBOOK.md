<!-- postgres:17.2, Docker Compose v2; инструкция написана до первого прогона, ожидаемые значения взяты из документации PostgreSQL -->
# B-tree: прогон на PostgreSQL 17

## Окружение

- Docker 24+ с плагином Docker Compose v2.
- Свободный порт 5432 на 127.0.0.1 и около 1 ГБ памяти под контейнер.
- Образ `postgres:17.2` (скачается при первом запуске).
- Файлы в одной папке: `compose.yaml`, `btree_levels.sql`, `btree_dedup.sql`.

## Шаг 1. Поднимаем PostgreSQL

```bash
docker compose -p wiki-b_tree up -d --wait
```

В выводе контейнер `db` в состоянии `Healthy`. Шаг прошёл, если `docker compose -p wiki-b_tree ps` показывает `healthy`.

## Шаг 2. Уровни дерева и порядок ключей

```bash
docker compose -p wiki-b_tree exec -T db psql -U postgres -v ON_ERROR_STOP=1 -f - < btree_levels.sql
```

Что смотреть:

- Индекс по `uuid` больше индекса по `bigint`: ключ 16 байт против 8 и случайные вставки.
- `bt_metap`: `level` корня 2 для 1 млн строк (корень, внутренний уровень, листья).
- Заполнение листьев: у монотонного ключа около 90% (fillfactor по умолчанию при делении самой правой страницы), у UUID v4 заметно ниже, порядка 70%, из-за делений посередине.
- `EXPLAIN`: `Index Scan` или `Index Only Scan`, в `Buffers` единицы страниц на точечный поиск; на диапазоне страниц больше, но спуск один.

Шаг прошёл, если psql завершился без `ERROR`.

## Шаг 3. Дедупликация

```bash
docker compose -p wiki-b_tree exec -T db psql -U postgres -v ON_ERROR_STOP=1 -f - < btree_dedup.sql
```

Ожидается: `dup_on_idx` в разы меньше `dup_off_idx`; на первом листе `dup_on_idx` есть строки с `posting_lists` больше нуля, у `dup_off_idx` их ноль.

## Шаг 4. Убираем стенд

```bash
docker compose -p wiki-b_tree down -v
```

## Если не так

- `port is already allocated`: на 5432 уже есть PostgreSQL. Остановите его или поменяйте левую часть порта в `compose.yaml`.
- `extension "pageinspect" is not available`: используется не официальный образ; нужен `postgres:17.2`.
- `function bt_multi_page_stats does not exist`: версия PostgreSQL ниже 16, проверьте тег образа.
- Заполнение листьев одинаковое у обоих индексов: индексы создали после загрузки данных, в этом случае дерево строится из сортировки без page split.
- Контейнер не становится healthy или убит по OOM: освободите память, лимит контейнера 1 ГБ.
