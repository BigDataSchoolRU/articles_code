# Как поднять демо model monitoring у себя

Окружение: Docker 24+ с плагином compose v2 (нужна команда `docker compose cp`), образ `python:3.12-slim`, доступ в интернет для `pip install` (pandas 2.2.3, numpy 2.1.3). Память контейнера ограничена 1 ГБ, порты не пробрасываются, каталог с хоста не монтируется: скрипт копируется в контейнер, результаты копируются обратно.

Важно: скрипт иллюстрирует механизм baseline → ограничения → нарушения → алерт. Это не реализация SageMaker Model Monitor и не Vertex AI Model Monitoring, пороги выбраны для примера.

Все команды выполняйте из папки, где лежит `compose.yaml`.

## 1. Запускаем контейнер

```bash
docker compose -p wiki-model_monitoring up -d --wait
```

В выводе: `Container wiki-model_monitoring-monitor-1 Healthy`. Шаг прошёл, если команда завершилась с кодом 0.

## 2. Ставим зависимости

```bash
docker compose -p wiki-model_monitoring exec monitor pip install -q pandas==2.2.3 numpy==2.1.3
```

Ошибок быть не должно, предупреждение pip о root допустимо.

## 3. Копируем скрипт в контейнер

```bash
docker compose -p wiki-model_monitoring cp monitor_baseline.py monitor:/app/monitor_baseline.py
```

Команда ничего не печатает или сообщает о скопированных байтах. Проверка: `docker compose -p wiki-model_monitoring exec monitor ls /app` показывает `monitor_baseline.py`.

## 4. Считаем baseline и отчёт о нарушениях

```bash
docker compose -p wiki-model_monitoring exec monitor python /app/monitor_baseline.py
```

Ожидаемо: строка `baseline сохранён`, для окна `clean` ноль или почти ноль нарушений, для окна `drifted` строки `ALERT` по `age` (mean_shift, out_of_range), `income` (completeness) и `channel` (unknown_category), accuracy ниже, чем у clean. В контейнере в `/app` появятся `baseline.json`, `violations_clean.json`, `violations_drifted.json`.

## 5. Забираем отчёты на хост

```bash
docker compose -p wiki-model_monitoring cp monitor:/app/baseline.json .
docker compose -p wiki-model_monitoring cp monitor:/app/violations_drifted.json .
```

Шаг прошёл, если файлы появились рядом с `compose.yaml` и в `violations_drifted.json` непустой массив `violations`.

## 6. Останавливаем

```bash
docker compose -p wiki-model_monitoring down -v
```

## Если не так

- `pip install` висит или падает: у контейнера нет доступа в сеть, проверьте прокси Docker.
- `ModuleNotFoundError: pandas`: шаг 2 не выполнен в том же контейнере, или контейнер пересоздавался после него.
- `can't open file '/app/monitor_baseline.py'`: пропущен шаг 3 или контейнер пересоздан, скопируйте файл заново.
- `unknown command: docker compose cp`: обновите плагин compose до актуальной v2.
- Число нарушений немного отличается: генератор зафиксирован seed=42, но на других версиях numpy выборка может различаться.
