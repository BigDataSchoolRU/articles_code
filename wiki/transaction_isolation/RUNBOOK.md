# Изоляция транзакций: стенд PostgreSQL

Три сценария в двух параллельных сессиях: неповторяющееся чтение в READ COMMITTED, write skew в REPEATABLE READ, ошибка сериализации SQLSTATE 40001 и повтор транзакции в SERIALIZABLE.

Ожидаемые значения ниже выведены из логики сценариев и документации PostgreSQL. Фактический вывод смотрите в своём прогоне.

## Окружение

- Docker с плагином Compose v2 (нужны флаг `--wait` и команда `docker compose cp`).
- Образы `postgres:18.0` и `python:3.12.7-slim-bookworm`, библиотека `psycopg[binary]==3.2.3`. Тег 18.0 это первый релиз линии 18; актуальный патч есть на https://www.postgresql.org/docs/release/.
- Доступ в интернет: загрузка образов и установка psycopg внутри контейнера.
- Свободный порт 5432 на 127.0.0.1 и около 1.5 ГБ памяти.
- Python на хосте не нужен: демо запускаются из контейнера `client`.

Все команды выполняются из папки с `compose.yaml`. Каталог хоста в контейнер не монтируется, файлы демо копируются внутрь на шаге 2.

## Шаг 1. Поднять стенд

Запускаем PostgreSQL и контейнер с Python, ждём готовности базы.

```bash
docker compose -p wiki-transaction_isolation up -d --wait
docker compose -p wiki-transaction_isolation ps
```

В выводе `ps` два сервиса: `postgres` со статусом `healthy` и `client` со статусом `running`. Шаг прошёл, если команда `up` вернула код 0.

## Шаг 2. Скопировать демо в контейнер client

Кладём файл зависимостей и три сценария в каталог `/demo` внутри контейнера.

```bash
docker compose -p wiki-transaction_isolation exec -T client mkdir -p /demo
for f in requirements.txt read_committed_nonrepeatable_read.py repeatable_read_write_skew.py serializable_retry.py; do
  docker compose -p wiki-transaction_isolation cp "$f" "client:/demo/$f"
done
docker compose -p wiki-transaction_isolation exec -T client ls -1 /demo
```

Команда `ls` печатает четыре имени: `requirements.txt` и три файла `.py`. Если все четыре на месте, шаг прошёл.

## Шаг 3. Поставить psycopg в контейнер client

```bash
docker compose -p wiki-transaction_isolation exec -T client \
  pip install --no-cache-dir --root-user-action=ignore -r /demo/requirements.txt
docker compose -p wiki-transaction_isolation exec -T client \
  python -c "import psycopg; print(psycopg.__version__)"
```

Вторая команда печатает `3.2.3`. Если версия напечаталась, шаг прошёл.

## Шаг 4. READ COMMITTED: неповторяющееся чтение

Сессия A дважды читает одну строку в одной транзакции, между чтениями сессия B меняет её и фиксирует изменение.

```bash
docker compose -p wiki-transaction_isolation exec -T client \
  python /demo/read_committed_nonrepeatable_read.py
```

В выводе видны шаги с метками `[A]` и `[B]`. `SHOW default_transaction_isolation` показывает уровень по умолчанию, у PostgreSQL это `read committed`. Первое чтение баланса даёт 100, второе 30. Шаг прошёл, если последняя строка сообщает, что неповторяющееся чтение воспроизведено, и код возврата 0.

## Шаг 5. REPEATABLE READ: стабильный снимок и write skew

Обе сессии проверяют инвариант «на дежурстве хотя бы один врач» и снимают с дежурства разные строки.

```bash
docker compose -p wiki-transaction_isolation exec -T client \
  python /demo/repeatable_read_write_skew.py
```

Сессия A видит двух дежурных и до, и после чужого COMMIT: снимок не меняется. Обе транзакции фиксируются без ошибок, итоговый счётчик дежурных равен 0. Шаг прошёл, если в конце есть строки про стабильный снимок и про воспроизведённый write skew, код возврата 0.

## Шаг 6. SERIALIZABLE: ошибка 40001 и повтор

Тот же порядок шагов, но уровень SERIALIZABLE и цикл повтора на стороне клиента.

```bash
docker compose -p wiki-transaction_isolation exec -T client \
  python /demo/serializable_retry.py
```

На первой попытке сессии A появляется строка `!! SQLSTATE 40001` с текстом ошибки от сервера. Ошибка может прийти на `UPDATE` или на `COMMIT`, сценарий ловит оба случая. На второй попытке A читает уже одного дежурного и отказывается от изменения. Шаг прошёл, если итоговая строка показывает хотя бы одну ошибку 40001, на дежурстве остался 1 врач и код возврата 0.

## Шаг 7. Остановить стенд

```bash
docker compose -p wiki-transaction_isolation down -v
```

Контейнеры и сеть проекта удалены. Проверка: `docker compose -p wiki-transaction_isolation ps` выводит пустой список.

## Если не так

- `up` падает с `port is already allocated`: порт 5432 занят локальным PostgreSQL. Остановите его или поменяйте левую часть в `127.0.0.1:5432:5432`; демо ходят в базу по внутренней сети compose и от номера порта на хосте не зависят.
- `postgres` не становится `healthy`: смотрите `docker compose -p wiki-transaction_isolation logs postgres`. Частая причина это нехватка памяти или остатки прошлого запуска, помогает `down -v` и повторный `up`.
- `manifest unknown` при загрузке образа: тег недоступен в вашем реестре. Возьмите актуальный патч линии 18 и поправьте `image` в `compose.yaml`.
- `docker compose cp` сообщает, что файла нет: команда запущена не из папки с демо. Перейдите в папку с `compose.yaml` и повторите шаг 2.
- `python: can't open file '/demo/...'`: шаг 2 пропущен или контейнер `client` пересоздан. Файлы живут внутри контейнера, после пересоздания повторите шаги 2 и 3.
- `pip install` не проходит: у контейнера нет доступа в интернет или к PyPI. Проверьте прокси Docker.
- `ModuleNotFoundError: No module named 'psycopg'`: шаг 3 пропущен или контейнер `client` пересоздан, повторите установку.
- Сценарий сообщает «НЕ воспроизвелось» и возвращает код 1: порядок шагов нарушен чужой активностью в базе `demo` или у сервера изменены настройки. Запускайте демо по одному на чистом стенде.
- Нужно подключиться с хоста: `psql -h 127.0.0.1 -p 5432 -U postgres demo`, пароль на стенде не запрашивается. Вне локального стенда такую настройку не используйте.
