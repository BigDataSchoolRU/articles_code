<!-- Kafka 4.3.2 (apache/kafka:4.3.2), confluent-kafka 2.11.1, руководство к демо kafka_peak_capacity -->
# RUNBOOK: отказ брокеров Kafka 4.3.2 и шторм повторов

## Окружение

- Docker с Compose v2, свободно около 6 ГБ RAM (3 брокера по `mem_limit: 2g`).
- Python 3.10+.
- Порты 127.0.0.1:19092, 29092, 39092 свободны.
- Переменные окружения не нужны: стенд локальный, без ключей.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Шаг 1. Поднять кластер

```bash
docker compose up -d --wait
docker compose ps
```

В выводе три сервиса kafka1, kafka2, kafka3 в статусе `healthy`. Шаг прошёл, если `--wait` вернул код 0.

## Шаг 2. Расчёт запаса N/(N−F)

```bash
.venv/bin/python 01_capacity_math.py
```

Таблица: для N=3, F=1 множитель 1.50, в колонке `допустимая_загрузка_в_норме` значение 66.7, с пиком x3 — 22.2%. Это формула, не замер.

## Шаг 3. Топик peak

```bash
.venv/bin/python 02_create_topic.py
```

В выводе `--describe` шесть партиций, у каждой `Isr` из трёх узлов, последняя строка `исходный ISR полный`.

## Шаг 4. Отказ kafka3, затем kafka2

```bash
.venv/bin/python 03_broker_failure_retry_storm.py
```

Идёт несколько минут. Что смотреть:
- `stats ...: txretries=... {'b1': .., 'b2': .., 'b3': ..}` раз в секунду;
- в фазе `stop_kafka3` ISR сжимается до двух реплик (в прогоне примерно через 6 с после stop), доставка идёт без ошибок;
- в фазе `stop_kafka2` ISR сжимается до одной реплики, растёт `queue`, в delivery report появляются ошибки (в прогоне `_MSG_TIMED_OUT`; txretries при этом могут оставаться 0);
- в фазе `recovery` строка `ISR расширился до 3 ... через N с` (в прогоне 15.7 с);
- в сводке счётчики `NOT_ENOUGH_REPLICAS`, `NOT_ENOUGH_REPLICAS_AFTER_APPEND`, `_MSG_TIMED_OUT`, `REQUEST_TIMED_OUT`.

Шаг прошёл, если код выхода 0. Какой именно код ошибки придёт, зависит от того, успел ли кластер сжать ISR: в combined-режиме после остановки двух узлов из трёх теряется кворум контроллеров, и вместо `NOT_ENOUGH_REPLICAS` можно увидеть таймауты. Скрипт печатает то, что пришло на самом деле.

## Шаг 5. Отставание группы peak-cg

```bash
.venv/bin/python 04_consumer_lag.py
```

Два вывода `kafka-consumer-groups.sh --describe`: `LAG до разбора` больше нуля, `LAG после разбора: 0`. Код выхода 0.

## Шаг 6. Убрать стенд

```bash
docker compose down -v
```

## Если не так

- `кластер не готов`: проверьте `docker compose ps` и `docker compose logs kafka1`; частая причина — нехватка памяти.
- `docker pull apache/kafka:4.3.2` не находит образ: тег недоступен, прогон на заявленной версии невозможен.
- Шаг 4 упал на середине: брокеры поднимаются в блоке finally, но проверьте `docker start kafka2 kafka3` вручную.
- `ISR не восстановился` за отведённое скриптом время: посмотрите логи kafka2/kafka3, реплики могут догонять дольше на медленном диске.
- В шаге 5 LAG до разбора 0: консьюмер успел всё прочитать, увеличьте задержку `time.sleep` в медленной фазе.
