# RUNBOOK: LLM routing на LiteLLM proxy

Происхождение: пример собран по документации LiteLLM (routing, proxy/reliability). Бэкенды имитируются через `mock_response`, ключи провайдеров не нужны.

## Окружение

- Docker 24+ с плагином Compose v2.
- Python 3.9+ (только стандартная библиотека).
- Свободен порт 4000 на 127.0.0.1, около 2 ГБ памяти под контейнер.
- Не меньше 10 ГБ свободного места на диске, где лежит хранилище Docker: образ LiteLLM крупный, при pull слои скачиваются и одновременно распаковываются.
- Доступ к ghcr.io для загрузки образа `ghcr.io/berriai/litellm:main-v1.77.3-stable`.

Проверить место:

```bash
df -h "$(docker info --format '{{.DockerRootDir}}')"
```

В колонке `Avail` должно быть не меньше 10 ГБ.

## Шаг 1. Поднять прокси

```bash
docker compose -p wiki-llm_routing up -d --wait
```

В выводе сервис `litellm` в состоянии `Healthy`. Шаг прошёл, если команда вернула код 0.

## Шаг 2. Проверить список алиасов

```bash
curl -s http://127.0.0.1:4000/v1/models
```

В JSON есть модели `strong` и `cheap`.

## Шаг 3. Fallback при отказе первой модели

```bash
python3 demo_fallback.py
```

Ожидаем два блока. В первом `текст: ответ от strong`. Во втором запрошен `strong`, но текст `ответ от cheap`, а `model в ответе` содержит `mock-cheap`. Это и есть fallback. Также печатаются заголовки `x-litellm-*`, их набор зависит от версии.

## Шаг 4. Правило по длине промпта

```bash
python3 demo_length_rule.py
```

Короткий промпт уходит на `cheap`, длинный (больше 200 символов) на `strong`. Правило живёт в клиентском коде, а не в LiteLLM.

## Шаг 5. Остановить

```bash
docker compose -p wiki-llm_routing down -v
```

## Если не так

- **`no space left on device` при pull.** Не хватает места в хранилище Docker. `docker system df` показывает, что занимает диск. Освободите место точечно: `docker compose -p wiki-llm_routing down -v` убирает остатки прошлого запуска этого примера, `docker image rm <образ>:<тег>` удаляет по имени образ, который вы скачивали сами и который больше не нужен (например, старый тег `ghcr.io/berriai/litellm`). Общие команды `docker system prune`, `docker image prune` и `docker builder prune` не используйте: на общем хосте они удаляют образы и кэш чужих проектов. Затем повторите шаг 1.
- **pull access denied или manifest unknown.** Тег образа не найден. Выберите существующий тег на https://github.com/BerriAI/litellm/pkgs/container/litellm и замените его в `compose.yaml`.
- **Контейнер не становится healthy.** Посмотрите `docker compose -p wiki-llm_routing logs litellm`. Часто виноват синтаксис `litellm_config.yaml`.
- **Во втором вызове ответил strong или пришла ошибка 500.** Ваша версия может не поддерживать `mock_testing_fallbacks` или не принимать `mock_response` без ключа. Сверьтесь с документацией proxy/reliability для вашей версии.
- **Порт 4000 занят.** Освободите порт или поменяйте левую часть проброса в `compose.yaml` и порт в строке `URL` в `demo_fallback.py` и `demo_length_rule.py`.
- **Заголовков x-litellm нет.** Это зависит от версии. Ориентируйтесь на поля `model` и `текст`.
