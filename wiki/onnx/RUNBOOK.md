<!-- Пины: python:3.12-slim, onnx==1.23.2, onnxruntime==1.23.2. Факт из прогона: onnx 1.23.2 по умолчанию пишет IR 14 / opset 28, onnxruntime 1.23.2 читает IR не выше 11 -->
# ONNX: сборка, проверка и запуск модели

## Окружение

- Docker с плагином `docker compose` v2.
- Доступ к Docker Hub и PyPI (контейнер ставит `onnx==1.23.2`, `onnxruntime==1.23.2`, `numpy`).
- Около 2 ГБ свободной памяти, порты не нужны.
- Файлы: `compose.yaml`, `build_check.py`, `run_inference.py`, `external_data.py` в одной папке; команды ниже выполняются из неё.
- Каталог с хоста в контейнер не монтируется: каждый скрипт передаётся интерпретатору через stdin (`python - < файл`).

## Шаг 1. Поднять контейнер

```bash
docker compose -p wiki-onnx up -d --wait
```

Ожидаем: сервис `demo` в состоянии `Healthy`. Шаг прошёл, если команда вернулась без ошибки (healthcheck ждёт окончания `pip install`).

## Шаг 2. Собрать граф и проверить checker

```bash
docker compose -p wiki-onnx exec -T demo python - < build_check.py
```

Ожидаем строки `checker: OK`, `ir_version: 14`, `opset_import: domain='' version=28`, `nodes: ['MatMul', 'Add']`, `initializers: ['W', 'B']`. Это значения по умолчанию для onnx 1.23.2: `make_model` берёт самые новые версии формата, которые знает библиотека.

## Шаг 3. Исполнить модель в ONNX Runtime

```bash
docker compose -p wiki-onnx exec -T demo python - < run_inference.py
```

Ожидаем `model ir_version: 10 opset: 21`, версию onnxruntime, `CPUExecutionProvider` в списке, матрицу `Y` и `match numpy: True`. Здесь формат зафиксирован явно: onnxruntime 1.23.2 отказывается грузить модель с IR 14 (`Unsupported model IR version: 14, max supported IR version: 11`).

Предупреждение `GPU device discovery failed` в stderr на машине без GPU безвредно: ORT работает на CPU.

## Шаг 4. Вынести веса в external data

```bash
docker compose -p wiki-onnx exec -T demo python - < external_data.py
```

Ожидаем два файла во временном каталоге контейнера: маленький `linear.onnx` (сотни байт) и `linear.onnx.data` примерно на 0,5 МБ; у тензора `W` `data_location= 1` и ключи `location`, `offset`, `length`; затем `checker by path: OK` и `match numpy: True`.

## Шаг 5. Убрать за собой

```bash
docker compose -p wiki-onnx down -v
```

## Если не так

- `up --wait` падает по таймауту: нет доступа к PyPI, смотрите `docker compose -p wiki-onnx logs demo`.
- Python молча ничего не выводит: проверьте, что указан флаг `-T` и перенаправление `< файл`, иначе скрипт не попадает в stdin контейнера.
- `Unsupported model IR version: N, max supported IR version: M`: onnx пишет формат новее, чем умеет читать установленный onnxruntime. Задайте при сборке `ir_version` не выше M и opset, который поддерживает ваш ORT (`helper.make_model(..., ir_version=10, opset_imports=[helper.make_opsetid("", 21)])`), либо обновите onnxruntime.
- `external_data.py` не находит `.data`: внешний файл должен лежать рядом с `.onnx` под тем именем, что записано в `location`.
