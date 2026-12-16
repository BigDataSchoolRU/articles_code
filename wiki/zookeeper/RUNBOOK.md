# RUNBOOK: ансамбль ZooKeeper из трёх узлов в Docker

## Окружение

- Linux или macOS, Docker Engine 24+ и плагин Docker Compose v2 (`docker compose version`).
- Bash 4+.
- Свободно около 1.5 ГБ ОЗУ (три контейнера по 512 МБ) и порты 2181, 2182, 2183 на 127.0.0.1.
- Доступ к Docker Hub для образа `zookeeper:3.9.3`. Тег не сверялся с releases.html. Если pull не проходит, подставьте актуальный stable-тег из https://zookeeper.apache.org/releases.html в `compose.yaml`.

Все команды выполняйте из каталога с файлами демо.

## Шаг 1. Поднять ансамбль

```bash
docker compose -p wiki-zookeeper up -d --wait
docker compose -p wiki-zookeeper ps
```

Ожидаем три сервиса zoo1, zoo2, zoo3 в состоянии `healthy`. Healthcheck зелёный, только когда узел знает свою роль, то есть кворум собран.

## Шаг 2. Роли и четырёхбуквенные команды

```bash
bash 01_ensemble.sh
```

В выводе: один узел с `Mode: leader`, два с `Mode: follower`; `imok` на ruok; в mntr `zk_server_state` и `zk_znode_count`. Размер данных печатается в КБ.

## Шаг 3. znode, версии, watch, эфемерные узлы

```bash
bash 02_znodes.sh
```

В выводе:
- `dataVersion = 1` после первого `set -v 0`;
- второй `set -v 0` даёт `BadVersion`;
- в сессии с watch приходит `WatchedEvent state:SyncConnected type:NodeDataChanged path:/demo/cfg`;
- пока сессия открыта, `ls /demo` показывает `eph`, а `ephemeralOwner` не равен `0x0`;
- после `quit` узла `eph` в списке нет.

## Шаг 4. Перевыборы и потеря кворума

```bash
bash 03_failover.sh
```

В выводе:
- после остановки лидера оставшиеся два узла снова имеют роли leader и follower, время перевыборов печатается в секундах;
- запись при 2 из 3 проходит (`Created /after_failover`);
- при 1 из 3 `zkServer.sh status` сообщает об ошибке, запись не завершается (rc 124);
- после возврата узлов у всех снова есть роль.

## Шаг 5. Убрать стенд

```bash
docker compose -p wiki-zookeeper down -v
```

Контейнеры и тома удалены.

## Если не так

- **pull не находит образ.** Тег `3.9.3` мог устареть. Возьмите stable-тег с releases.html и поправьте `image` в `compose.yaml`.
- **`up --wait` не дожидается healthy.** Посмотрите `docker compose -p wiki-zookeeper logs zoo1`. Частые причины: занятые порты 2181-2183 или нехватка памяти.
- **ruok пустой.** Команда не попала в `ZOO_4LW_COMMANDS_WHITELIST`; проверьте переменную в `compose.yaml`.
- **В шаге 3 нет строки WatchedEvent.** Сессия watch закрылась раньше `set`. Повторите на менее загруженной машине.
- **Перевыборы дольше ожидаемого.** Время зависит от нагрузки хоста. Скрипт ждёт до 40 с на узел.
- **Остались контейнеры после сбоя.** Выполните команду из шага 5.
