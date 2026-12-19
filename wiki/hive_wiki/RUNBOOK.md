# RUNBOOK: Apache Hive в Docker, партиции и EXPLAIN в Beeline

## Окружение

- Linux или macOS, Docker Engine с Docker Compose v2 (`docker compose version`).
- Свободно около 4 ГБ памяти под контейнер (в compose задан `mem_limit: 4g`) и доступ к Docker Hub.
- Свободно не меньше 5 ГБ на диске, где лежат данные Docker: образ `apache/hive` крупный, его слои распаковываются при загрузке.
- Свободные порты 10000 и 10002 на 127.0.0.1.
- Образ `apache/hive:4.0.1`. Совпадение этого тега с текущей линией на hive.apache.org я не сверял: проверьте и при необходимости поменяйте тег в `compose.yaml`.

В каталоге должны лежать `compose.yaml` и `demo.sql`.

## Шаг 0. Проверяем место на диске

```bash
df -h "$(docker info -f '{{.DockerRootDir}}')"
docker system df
```

Вывод: в колонке `Avail` не меньше 5 ГБ. Если места мало, посмотрите по `docker system df -v`, что его занимает, и удалите только своё: остатки прошлого запуска этого примера (`docker compose -p wiki-hive_wiki down -v`) и образы, которые вы скачивали сами и которые больше не нужны, по имени, например `docker image rm apache/hive:4.0.1`. Общие команды `docker system prune`, `docker image prune` и `docker builder prune` здесь не подходят: на общем хосте они удаляют образы и кэш чужих проектов. Шаг прошёл, если места хватает.

## Шаг 1. Поднимаем HiveServer2

Hive стартует с встроенным Metastore на Derby и локальной файловой системой вместо HDFS.

```bash
docker compose -p wiki-hive_wiki up -d --wait
```

Вывод: сервис `hive` в состоянии `Healthy`. Первый старт занимает 1–2 минуты: инициализируется схема Derby. Шаг прошёл, если команда вернула код 0.

## Шаг 2. Проверяем версию

```bash
docker compose -p wiki-hive_wiki exec hive hive --version
```

Вывод: первая строка вида `Hive 4.0.1`. Шаг прошёл, если версия совпала с тегом образа.

## Шаг 3. Запускаем сценарий в Beeline

```bash
docker compose -p wiki-hive_wiki exec -T hive \
  beeline -u 'jdbc:hive2://localhost:10000/' --outputformat=table -f /demo/demo.sql
```

В выводе по порядку: значение `hive.execution.engine`; результат `SELECT` с тремя строками для `country='ru'`; агрегат по двум странам; `SHOW PARTITIONS` с `country=de` и `country=ru`; дерево плана `EXPLAIN` и список таблиц и партиций из `EXPLAIN DEPENDENCY`; `DESCRIBE FORMATTED` с форматом ORC, расположением таблицы и колонкой партиционирования. Шаг прошёл, если Beeline завершился с кодом 0 и в `SHOW PARTITIONS` две партиции.

Консоль HiveServer2 открывается на http://127.0.0.1:10002.

## Шаг 4. Убираем стенд

```bash
docker compose -p wiki-hive_wiki down -v
```

Вывод: контейнер и том удалены.

## Если не так

- **`no space left on device` при загрузке образа.** Не хватает места в каталоге данных Docker. Проверьте `df -h` и `docker system df`, освободите место точечно, как в шаге 0: `docker compose -p wiki-hive_wiki down -v` и удаление своих ненужных образов по имени (`docker image rm <образ>:<тег>`), без `docker system prune` и `docker image prune`. Затем повторите шаг 1.
- **`up --wait` висит или контейнер unhealthy.** Посмотрите `docker compose -p wiki-hive_wiki logs hive`. Чаще всего HiveServer2 ещё не успел стартовать: подождите и повторите. Проверьте, что порты 10000 и 10002 свободны.
- **Не тянется образ.** Проверьте, что тег `apache/hive:4.0.1` существует на Docker Hub и есть доступ к сети.
- **`INSERT` падает при запуске задачи.** Встроенный стенд без YARN и Tez-кластера зависит от движка выполнения по умолчанию. Посмотрите значение `hive.execution.engine` в начале вывода и логи контейнера. Образ рассчитан на локальный режим, но в вашей версии настройки могут отличаться.
- **`Connection refused` в Beeline.** HiveServer2 ещё не принимает подключения. Повторите шаг 3 через 30 секунд.
- **Нехватка памяти (контейнер убит, код 137).** Освободите память Docker или закройте лишние контейнеры.
