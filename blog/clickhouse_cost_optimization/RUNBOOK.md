<!-- ClickHouse 26.8.62.8, SeaweedFS 4.57, clickhouse-connect 0.8.18: инструкция читателя к статье clickhouse_cost_optimization -->
# RUNBOOK: оптимизация стоимости ClickHouse на стенде

## Окружение

- Docker с Compose v2, свободно около 8 ГБ RAM (ClickHouse 6g, SeaweedFS 1g).
- Python 3.10+.
- Переменные окружения не нужны: S3-бакет на SeaweedFS открыт анонимно, ClickHouse доступен пользователю default только на 127.0.0.1.

## Структура каталога

Все скрипты запускаются из корня проекта, рядом с ними должен лежать пакет `chlib`:

```
compose.yaml
config/storage.xml
requirements.txt
chlib/__init__.py
01_version.py ... 07_memory_limit.py
```

## Вспомогательный модуль chlib

Скрипты делают `from chlib import client, table` (и `clean`). Создайте файл `chlib/__init__.py` с таким содержимым:

```python
# clickhouse-connect 0.8.18: общий помощник демо, написан для статьи clickhouse_cost_optimization
import re
import sys
import time

import clickhouse_connect


def clean(text: str) -> str:
    # убираем пути к домашнему каталогу и интерпретатору, длину сообщения не режем
    text = re.sub(r"/(home|root)/[^\s'\"]*", "<path>", str(text))
    text = re.sub(r"/usr/(local/)?bin/python[0-9.]*", "<python>", text)
    return text


def client(timeout: int = 120):
    # ждём готовности ClickHouse на 127.0.0.1:8123
    last = None
    for _ in range(timeout):
        try:
            c = clickhouse_connect.get_client(host="127.0.0.1", port=8123, username="default",
                                              send_receive_timeout=600)
            c.command("SELECT 1")
            return c
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1)
    print("ClickHouse недоступен на 127.0.0.1:8123:", clean(last))
    sys.exit(2)


def table(rows, headers):
    widths = [max(len(str(h)), *(len(str(r[i])) for r in rows)) if rows else len(str(h)) for i, h in enumerate(headers)]
    print("  ".join(str(h).ljust(w) for h, w in zip(headers, widths)))
    for r in rows:
        print("  ".join(str(v).ljust(w) for v, w in zip(r, widths)))
```

`client()` ждёт до 120 с, пока ClickHouse ответит на 127.0.0.1:8123, `table()` печатает строки выровненной таблицей, `clean()` убирает локальные пути из текста ошибок.

## 1. Поднять стенд

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
docker compose up -d --wait
```

В выводе сервисы seaweedfs и clickhouse в состоянии Healthy, bucket завершился с кодом 0.

## 2. Версия и политики хранения

```bash
.venv/bin/python 01_version.py
```

Ожидаем `version(): 26.8.62.8`, политику hot_cold с томами hot и cold, политику s3_only с томом main и диски hot, s3_cold, s3_cache.

## 3. Кодеки

```bash
.venv/bin/python 02_codecs.py
```

По каждой таблице байты по колонкам и время вставки, в конце сводка. Шаг прошёл, если codec_special и codec_lowcard меньше codec_lz4.

## 4. Tiered storage

```bash
.venv/bin/python 03_tiered.py
```

Парты больше max_part_bytes тома hot (8388608 в выводе 01), поэтому уже после вставок они на s3_cache; после OPTIMIZE FINAL слитый парт тоже на s3_cache.

## 5. Кэш поверх S3

```bash
.venv/bin/python 04_cache.py
```

Таблица создаётся с политикой s3_only, строка `диски партов: ['s3_cache']`. У cache_run_1 байты из S3, у cache_run_2 байты из кэша больше нуля.

## 6. TTL без мутаций

```bash
.venv/bin/python 05_ttl.py
```

Партиций становится меньше, `мутаций в system.mutations: 0`.

## 7. Materialized view

```bash
.venv/bin/python 06_mv.py
```

У mv_agg read_rows на порядки меньше, чем у mv_raw (112 против 10000000), а memory примерно в 3,7 раза меньше (4.29 против 15.77 MiB).

## 8. Лимит памяти

```bash
.venv/bin/python 07_memory_limit.py
```

Ожидаем текст ошибки с MEMORY_LIMIT_EXCEEDED и строку `лимит сработал`.

## 9. Остановить стенд

```bash
docker compose down -v
```

## Если не так

- `ModuleNotFoundError: No module named 'chlib'`: создайте `chlib/__init__.py` из раздела выше и запускайте скрипты из корня проекта.
- `ClickHouse недоступен`: `docker compose logs clickhouse`, частая причина — ошибка в config/storage.xml или занятый порт 8123.
- bucket завершился с ошибкой: SeaweedFS ещё не поднял S3, повторите `docker compose up -d --wait`.
- В 01 нет политики s3_only: контейнер поднят со старым config/storage.xml, выполните `docker compose down -v` и поднимите заново.
- В 03 парт остался на hot: проверьте, что размер парта (колонка bytes) больше max_part_bytes тома hot из вывода 01.
- В 04 байты из кэша равны нулю: проверьте, что у диска s3_cache непустой cache_path в выводе 01.
- В 05 TTL не сработал: фоновый пул занят, запустите скрипт повторно.
- В 07 запрос прошёл: на машине меньше ядер, увеличьте число строк в numbers().
