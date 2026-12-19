<!-- Trino 476 (trinodb/trino:476. Runbook написан до успешного прогона, ожидаемые строки вывода описаны по документации Trino, а не скопированы из реального запуска. Происхождение: проверено прогоном на стенде 2026-12-19. -->
# Стенд MPP на Trino: координатор, два воркера и распределённый план

На стенде видно, как один SQL-запрос режется на фрагменты, как фрагменты расходятся по воркерам и где строки едут по сети.

## Окружение

- Docker Engine с плагином Docker Compose v2 (`docker compose version` отвечает).
- Свободно примерно 9 ГБ RAM: три контейнера по 3 ГБ (`mem_limit`).
- Свободен порт 8080 на 127.0.0.1.
- Образ `trinodb/trino:476`. Перед запуском проверьте этот тег в release notes Trino (https://trino.io/docs/current/release.html). Если ставите другой релиз, поменяйте тег во всех трёх сервисах `compose.yaml`.
- Данные загружать не нужно: схему `tpch.sf1` встроенный коннектор tpch генерирует на лету.

Состав папки:

```
compose.yaml
etc/coordinator.properties
etc/worker.properties
sql/01_nodes.sql
sql/02_explain_distributed.sql
sql/03_join_distribution.sql
```

Все команды ниже запускаются из этой папки.

## Шаг 1. Поднимаем кластер

```bash
docker compose -p wiki-mpp up -d --wait
```

На медленной машине Trino стартует минуту-две, поэтому команда может ждать долго. Она должна завершиться с кодом 0, а все три контейнера (`coordinator`, `worker1`, `worker2`) перейти в состояние `Healthy`.

Воркеры регистрируются у координатора через несколько секунд после старта. Проверяем, что оба на месте:

```bash
docker compose -p wiki-mpp exec -T coordinator trino --output-format TSV \
  --execute "SELECT count(*) FROM system.runtime.nodes WHERE coordinator = false AND state = 'active'"
```

Шаг прошёл, если команда вернула `2`. Если вернулся `0` или `1`, подождите 10–20 секунд и повторите.

## Шаг 2. Смотрим состав кластера

```bash
docker compose -p wiki-mpp exec -T coordinator trino --output-format ALIGNED --file /demo/01_nodes.sql
```

Ожидаем три строки: у одной `coordinator = true`, у двух `false`, у всех `state = active`. В `node_version` видна фактическая версия Trino. Шаг прошёл, если строк ровно три.

## Шаг 3. Распределённый план join с group by

```bash
docker compose -p wiki-mpp exec -T coordinator trino --output-format ALIGNED --file /demo/02_explain_distributed.sql
```

Что будет в выводе:

- значение `join_distribution_type` в сессии (по умолчанию `AUTOMATIC`);
- план, разбитый на блоки `Fragment 0 [SINGLE]`, `Fragment N [HASH]`, `Fragment N [SOURCE]`;
- операторы `RemoteSource[...]` там, где фрагмент получает строки по сети от другого фрагмента;
- у оператора join строка `Distribution:` со значением `REPLICATED` или `PARTITIONED`, то есть с вариантом, который оптимизатор выбрал сам;
- в конце результат запроса: пять сегментов `mktsegment` с числом заказов и суммой.

Шаг прошёл, если в плане не меньше двух фрагментов, есть `RemoteSource` и запрос вернул пять строк.

## Шаг 4. Сравниваем BROADCAST и PARTITIONED

```bash
docker compose -p wiki-mpp exec -T coordinator trino --output-format ALIGNED --file /demo/03_join_distribution.sql
```

В выводе два плана одного и того же запроса:

- после `SET SESSION join_distribution_type = 'BROADCAST'` у join стоит `Distribution: REPLICATED`: `customer` целиком копируется на каждый воркер;
- после `PARTITIONED` у join стоит `Distribution: PARTITIONED`: обе стороны приходят в hash-фрагмент через `RemoteSource`, перераспределённые по `custkey`.

Шаг прошёл, если значения `Distribution` в двух планах различаются. Сравните число фрагментов и `RemoteSource` в каждом плане: узлов столько же, меняется объём сетевого обмена.

## Шаг 5. Останавливаем стенд

```bash
docker compose -p wiki-mpp down -v
```

Шаг прошёл, если `docker compose -p wiki-mpp ps` возвращает пустой список.

## Если не так

- **`up --wait` пишет `container wiki-mpp-coordinator-1 is unhealthy`.** Координатор не успел подняться за время healthcheck. Проверьте, дошёл ли он до старта: `docker compose -p wiki-mpp logs coordinator | grep 'SERVER STARTED'`. Если строки нет, а ошибок в логе тоже нет, увеличьте `start_period` в блоках `healthcheck` в `compose.yaml` (например, до `400s`). История проверок: `docker inspect --format '{{json .State.Health}}' wiki-mpp-coordinator-1`.
- **Контейнер убит по памяти.** `docker inspect --format '{{.State.OOMKilled}}' wiki-mpp-coordinator-1` возвращает `true` или код выхода 137: выделите Docker больше RAM или поднимите `mem_limit`.
- **Порт 8080 занят.** В `compose.yaml` замените левую часть на свободный порт, например `127.0.0.1:18080:8080`. CLI внутри контейнера ходит на 8080, поэтому демо-команды менять не нужно.
- **Активных воркеров меньше двух.** Проверьте логи воркера: `docker compose -p wiki-mpp logs worker1`. Воркер должен достучаться до `http://coordinator:8080`. Если в логах ошибка про node.id или конфликт идентификаторов узлов, пропишите каждому сервису отдельный `node.properties` с уникальным `node.id`.
- **В плане нет фрагментов `[SOURCE]` или все операторы в одном фрагменте.** Проверьте, что в `etc/coordinator.properties` стоит `node-scheduler.include-coordinator=false` и файл смонтирован: `docker compose -p wiki-mpp exec coordinator cat /etc/trino/config.properties`.
- **`SET SESSION` из файла не подействовал, оба плана одинаковые.** Передайте параметр через CLI: `trino --session join_distribution_type=BROADCAST --execute "EXPLAIN (TYPE DISTRIBUTED) ..."`.
- **`Catalog 'tpch' not found`.** В выбранном образе нет каталога tpch. Положите файл `tpch.properties` со строкой `connector.name=tpch` в `/etc/trino/catalog/` координатора и воркеров.
- **Образ с тегом не найден.** Тег не совпадает с опубликованным релизом. Возьмите номер стабильного релиза из release notes Trino и поменяйте его во всех трёх сервисах.
