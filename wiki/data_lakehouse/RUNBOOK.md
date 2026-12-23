<!-- Версии из брифа: SeaweedFS 4.48, Iceberg REST fixture 1.10.1, Spark 4.0.4 + Iceberg 1.10.1, Trino 484. Вывод получен прогоном стенда 11.12.2026. -->
# Data lakehouse локально: одна копия данных, два движка

## Окружение

- Docker с Compose v2 и около 9 ГБ свободной памяти: лимиты 1+1+4+3 ГБ.
- Доступ к Docker Hub и Maven Central.
- Свободные порты 8333, 8181 и 8080 на 127.0.0.1.
- Образы: `chrislusf/seaweedfs:4.48`, `apache/iceberg-rest-fixture:1.10.1`, `apache/spark:4.0.4-scala2.13-java17-python3-ubuntu`, `trinodb/trino:484`.

## Шаг 0. Ключи и jar-файлы

Придумайте свои значения ключей для локального S3. Затем создайте конфиг SeaweedFS и скачайте Iceberg runtime.

```bash
export LAKEHOUSE_S3_ACCESS_KEY=<ваш_ключ>
export LAKEHOUSE_S3_SECRET_KEY=<ваш_секрет>
printf '{"identities":[{"name":"demo","credentials":[{"accessKey":"%s","secretKey":"%s"}],"actions":["Admin","Read","Write","List","Tagging"]}]}\n' "$LAKEHOUSE_S3_ACCESS_KEY" "$LAKEHOUSE_S3_SECRET_KEY" > s3.json
mkdir -p jars
for a in iceberg-spark-runtime-4.0_2.13 iceberg-aws-bundle; do
  curl -fsSL -o jars/$a-1.10.1.jar https://repo1.maven.org/maven2/org/apache/iceberg/$a/1.10.1/$a-1.10.1.jar
done
```

Шаг прошёл, если в `jars/` лежат два непустых файла.

## Шаг 1. Поднять стенд и создать бакет

```bash
docker compose -p wiki-data_lakehouse up -d --wait
echo 's3.bucket.create -name warehouse' | docker compose -p wiki-data_lakehouse exec -T seaweedfs weed shell -master=localhost:9333
```

Ожидается: `up` завершается без ошибок. Команда `docker compose -p wiki-data_lakehouse ps` показывает 4 сервиса, у seaweedfs, iceberg-rest и trino статус healthy. Отдельно проверьте каталог: команда `curl -s http://127.0.0.1:8181/v1/config` должна вернуть JSON с полями `defaults` и `overrides`.

## Шаг 2. Запись из Spark

```bash
./spark_write.sh
```

Ожидается: `rows_after_two_inserts` равно 3, в списке снапшотов две строки с операцией `append`. Две вставки дали два снапшота.

## Шаг 3. Что лежит в бакете

```bash
./list_bucket.sh
```

Ожидается дерево `events/` с двумя каталогами:

- `metadata/` с файлами `*.metadata.json` и `*.avro`;
- `data/` с файлами `*.parquet`.

Таблица в lakehouse хранится как обычные файлы, метаданные лежат отдельно от данных.

## Шаг 4. Чтение из Trino

```bash
./trino_read.sh
```

Ожидается: три строки (1 click, 2 view, 3 buy) и те же два `snapshot_id`, что показал Spark. Trino не копировал данные: он нашёл текущие метаданные через тот же REST catalog.

## Шаг 5. Остановить стенд

```bash
docker compose -p wiki-data_lakehouse down -v
```

## Если не так

- `variable is not set`: переменные `LAKEHOUSE_S3_*` не экспортированы в текущем shell.
- `iceberg-rest is unhealthy`. Сначала посмотрите причину:
  - `docker compose -p wiki-data_lakehouse logs iceberg-rest`;
  - `docker inspect --format '{{json .State.Health}}' $(docker compose -p wiki-data_lakehouse ps -q iceberg-rest)`.

  Если в логе есть строка о старте сервера на порту 8181, а проверка всё равно падает, дело в healthcheck, а не в каталоге. Если в логе исключение при создании каталога, проверьте переменные `CATALOG_*` и доступность seaweedfs.
- Spark пишет `ClassNotFoundException SparkCatalog`: в `jars/` нет jar-файлов или скачана не та версия runtime.
- `403` или `AccessDenied` от S3: ключи в `s3.json` не совпадают с переменными окружения. Пересоздайте файл и перезапустите стенд.
- `NoSuchBucket`: пропущено создание бакета в шаге 1.
- Trino не видит таблицу или падает на чтении метаданных: возможно, его версия Iceberg несовместима с 1.10.1. Сверьте теги образов.
- Trino долго не становится healthy: не хватает памяти, проверьте `docker stats`.
