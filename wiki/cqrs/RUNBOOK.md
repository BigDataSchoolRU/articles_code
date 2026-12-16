# CQRS на PostgreSQL, Kafka и Redis: как повторить пример

Пример показывает один поток: команда пишет заказ в PostgreSQL и публикует событие в Kafka, проектор переносит событие в Redis, запрос читает только из Redis. У CQRS как паттерна версии нет, закреплены версии инструментов.

## Окружение

- Docker Engine с плагином Compose v2 (команды `docker compose up --wait` и `docker compose cp`).
- Около 4 ГБ свободной памяти: PostgreSQL 1 ГБ, Kafka 2 ГБ, Redis 512 МБ, контейнер с Python 512 МБ.
- Свободные порты на 127.0.0.1: 15432 (PostgreSQL), 29092 (Kafka), 16379 (Redis).
- Доступ к Docker Hub и PyPI.
- Python на вашей машине не нужен: скрипты запускаются в контейнере `demo`.

Версии: PostgreSQL 17.2, Apache Kafka 3.9.0 в режиме KRaft, Redis 7.4.1, Python 3.12.8, psycopg 3.2.3, confluent-kafka 2.6.1, redis-py 5.2.1.

Все команды выполняются из папки с файлами примера.

## Шаг 1. Поднять стенд

```bash
docker compose -p wiki-cqrs up -d --wait
docker compose -p wiki-cqrs ps
```

Команда `up` возвращает управление, когда все сервисы прошли проверку готовности. В выводе `ps` четыре сервиса: `postgres`, `kafka` и `redis` в состоянии `healthy`, `demo` в состоянии `running`. Шаг прошёл, если код возврата `up` равен 0.

## Шаг 2. Скопировать файлы в контейнер и поставить библиотеки

Папка с примером в контейнер не монтируется, поэтому файлы копируются в `/demo` явно:

```bash
for f in requirements.txt cqrs_command_handler.py cqrs_projector.py cqrs_read_lag.py; do
  docker compose -p wiki-cqrs cp "$f" "demo:/demo/$f"
done
docker compose -p wiki-cqrs exec -T demo ls /demo
```

В выводе `ls` четыре файла: `requirements.txt` и три скрипта `cqrs_*.py`.

```bash
docker compose -p wiki-cqrs exec -T demo pip install --no-cache-dir --root-user-action=ignore -r /demo/requirements.txt
```

В конце вывода строка `Successfully installed` с тремя закреплёнными пакетами и их зависимостями. Шаг прошёл, если ошибок нет и код возврата 0.

Если вы правите скрипт у себя, скопируйте его в контейнер заново: изменения на вашей машине сами в `/demo` не попадают.

## Шаг 3. Выполнить команды (сторона записи)

```bash
docker compose -p wiki-cqrs exec -T demo python3 /demo/cqrs_command_handler.py
```

В выводе:

- строка про топик `orders.events` (создан или уже есть);
- `команда PlaceOrder: заказ <uuid>, событие OrderPlaced partition=0 offset=...`;
- `команда PayOrder: заказ <uuid>, событие OrderPaid partition=0 offset=...`;
- строки `модель записи, orders` со `status=paid version=2` и две строки `модель записи, order_items`.

Шаг прошёл, если у двух событий есть offset. В Redis в этот момент пусто, проверка:

```bash
docker compose -p wiki-cqrs exec -T redis redis-cli --scan --pattern 'order_view:*'
```

Пустой вывод это и есть суть: запись уже состоялась, модель чтения о ней ещё не знает.

## Шаг 4. Запустить проектор

```bash
docker compose -p wiki-cqrs exec -T demo python3 /demo/cqrs_projector.py
```

Проектор читает топик с начала, применяет события и сам завершается после 15 секунд тишины. В выводе:

- две строки вида `offset=... OrderPlaced ... применено` и `offset=... OrderPaid ... применено`;
- `проектор остановлен: применено 2, пропущено 0`;
- JSON представления `order_view:<uuid>` с полями `status: paid`, `total: 3490.50`, `version: 2`;
- множество `customer_orders:ivanov` с идентификатором заказа.

Шаг прошёл, если поле `total` посчитано, а статус совпадает с моделью записи. Итога заказа в PostgreSQL нет: его вычислил проектор.

Повторный запуск проектора выведет `применено 0`: смещения группы зафиксированы, новых событий нет.

## Шаг 5. Увидеть отставание модели чтения

```bash
docker compose -p wiki-cqrs exec -T demo python3 /demo/cqrs_read_lag.py
```

Скрипт поднимает проектор в фоновом потоке и проводит два раунда. В каждом раунде две команды, после каждой чтение из Redis сразу и затем опрос раз в 5 мс до появления нового состояния.

- Раунд `пауза проектора 0 мс`: естественная задержка. Чтение сразу после команды может вернуть и старое, и уже новое состояние, это недетерминировано. Цифры зависят от машины.
- Раунд `пауза проектора 1500 мс`: проектор ждёт перед применением события. После `PlaceOrder` модель чтения отвечает `заказа нет`, после `PayOrder` отдаёт `status=new`, хотя в модели записи уже `status=paid`. Новое состояние появляется примерно через 1,5 секунды.

В конце блок `--- итог ---` с задержками по обоим раундам. Шаг прошёл, если код возврата 0 и в итоге нет строки `модель чтения не догнала запись`.

Паузу можно поменять:

```bash
docker compose -p wiki-cqrs exec -T -e SLOW_DELAY_MS=3000 demo python3 /demo/cqrs_read_lag.py
```

## Шаг 6. Посмотреть на данные руками (по желанию)

```bash
# Модель записи
docker compose -p wiki-cqrs exec -T postgres psql -U postgres -d shop -c "SELECT order_id, customer, status, version FROM orders"

# Поток событий
docker compose -p wiki-cqrs exec -T kafka /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server localhost:19092 --topic orders.events --from-beginning --timeout-ms 5000

# Модель чтения
docker compose -p wiki-cqrs exec -T redis redis-cli --scan --pattern 'order_view:*'
```

Количество заказов в PostgreSQL и ключей `order_view:*` в Redis совпадает, если проектор всё дочитал.

## Шаг 7. Остановить стенд

```bash
docker compose -p wiki-cqrs down -v
```

Контейнеры, сеть и тома удалены. Данные примера и скопированные в контейнер файлы не сохраняются.

## Если не так

- **`up` падает с `port is already allocated`.** Занят один из портов 15432, 29092, 16379. Поменяйте левую часть в секции `ports` в `compose.yaml`. Скрипты ходят к сервисам по внутренней сети, на них это не влияет.
- **`kafka` не становится `healthy`.** Смотрите `docker compose -p wiki-cqrs logs kafka`. Частая причина это нехватка памяти: брокеру нужно до 2 ГБ.
- **`docker compose cp` пишет `no such service` или `no container found`.** Стенд не поднят или команда запущена не из папки примера. Вернитесь к шагу 1.
- **`python3: can't open file '/demo/...'`.** Файлы не скопированы или контейнер `demo` был пересоздан. Повторите шаг 2 целиком.
- **`pip install` не может скачать пакеты.** Из контейнера нет выхода в PyPI. Проверьте сеть или прокси Docker.
- **`ModuleNotFoundError` при запуске скрипта.** Библиотеки не установлены или контейнер `demo` был пересоздан. Повторите шаг 2.
- **Правка в скрипте не влияет на результат.** В контейнере лежит старая копия. Скопируйте файл заново командой `docker compose -p wiki-cqrs cp`.
- **Проектор пишет `применено 0` при первом запуске.** Шаг 3 не выполнялся или группа `order-view-projector` уже прочитала события. Чтобы начать с нуля, выполните `down -v` и пройдите шаги заново.
- **В раунде без паузы чтение сразу после команды уже видит новые данные.** Это нормально: проекция иногда успевает. Именно поэтому во втором раунде стоит управляемая пауза.
- **`проектор не вышел в рабочий режим`.** Потребитель не получил партицию за 90 секунд. Проверьте состояние `kafka` и логи брокера.
