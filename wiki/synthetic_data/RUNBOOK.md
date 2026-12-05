<!-- Пин: python:3.12.16-slim, sdv 2.2.0, torch 2.15.0+cpu; прогнано на стенде 2026-12-06 -->
# Synthetic data на SDV: как поднять пример

## Окружение

- Docker 24+ с плагином Docker Compose v2. Проверено на Docker 29.1.3, Ubuntu 24.04, x86_64, без GPU.
- До 2 ГБ памяти под контейнер (лимит в `compose.yaml`).
- Около 2 ГБ диска под образ: SDV тянет PyTorch, в образ ставится его CPU-сборка.
- Интернет: PyPI и индекс PyTorch при сборке, публичное хранилище демо-наборов SDV при запуске.
- SDV 2.2.0 распространяется под лицензией BUSL-1.1 (Business Source License): перед коммерческим
  использованием проверьте её условия.

Файлы: `compose.yaml`, `Dockerfile`, `requirements.txt`, `generate_synthetic.py`.

Версии в собранном образе: Python 3.12.16, sdv 2.2.0, sdmetrics 0.33.1, rdt 2.1.0, copulas 0.15.0,
ctgan 0.13.0, torch 2.15.0+cpu, pandas 2.3.3, numpy 2.5.5.

## Шаг 1. Собрать образ и запустить контейнер

```bash
docker compose -p wiki-synthetic_data up -d --build --wait
```

Первая сборка занимает несколько минут: качается PyTorch. В конце вывода:
`Container wiki-synthetic_data-sdv-1 Healthy` или `Started`.

Проверка: `docker compose -p wiki-synthetic_data ps` показывает сервис `sdv` в состоянии `running`.

## Шаг 2. Проверить версию SDV

```bash
docker compose -p wiki-synthetic_data exec sdv python -c "import sdv; print(sdv.__version__)"
```

В выводе: `2.2.0`. Другая версия значит, что образ собран из старого кэша: пересоберите с `--build`.

## Шаг 3. Сгенерировать синтетику и оценить её

```bash
docker compose -p wiki-synthetic_data exec sdv python generate_synthetic.py
```

Скрипт работает около 10 секунд. Ключевые строки вывода:

```
sdv 2.2.0, pandas 2.3.3
Реальная таблица: 500 строк, 9 столбцов
Первичный ключ: guest_email
Типы столбцов (sdtype):
  guest_email: email, PII
  ...
  credit_card_number: credit_card_number, PII
...
Diagnostic score: 1.000
Quality score: 0.755
             Property     Score
0       Column Shapes  0.877272
1  Column Pair Trends  0.633539
Точных копий реальных строк: 0 из 500
Выезд раньше заезда: реальные 0, синтетика 213 из 500
Адресов из реальной таблицы в синтетике: 500 из 500
```

Шаг прошёл, если скрипт завершился без traceback и напечатал обе оценки. Предупреждение
`UserWarning: We strongly recommend saving the metadata using 'save_to_json'` безвредно.

Как читать последние строки:

- `Diagnostic score` 1.000: структура верна, типы и диапазоны значений совпадают с реальными.
- `Column Shapes` около 0.88: распределения отдельных столбцов похожи.
- `Column Pair Trends` около 0.63: связи между столбцами воспроизведены заметно хуже.
- 213 строк с выездом раньше заезда: синтезатор не знает этого правила, пока его не задали ограничением.
- 500 адресов из реальной таблицы: столбец `billing_address` распознан как категориальный, и его
  значения переезжают в синтетику как есть. Отсутствие точных копий строк не значит, что утечки нет.

## Шаг 4. Остановить стенд

```bash
docker compose -p wiki-synthetic_data down -v
```

## Если не так

- `ModuleNotFoundError: No module named 'sdv.evaluation.single_table'`: код написан под SDV 1.x.
  В SDV 2.x функции `evaluate_quality` и `run_diagnostic` импортируются из `sdv.evaluation`.
- `InvalidDataTypeError: The data parameter must be a dictionary containing exactly one table name`:
  в SDV 2.x `fit` принимает словарь `{имя таблицы: DataFrame}`, а не голый DataFrame. `sample` тоже
  возвращает словарь.
- `ConnectionError` при `download_demo`: нет доступа к хранилищу демо-данных. Проверьте сеть или прокси.
- Сборка качает гигабайты пакетов `nvidia-*`: PyTorch поставился с PyPI, а не с CPU-индекса. Проверьте
  первую строку `RUN` в `Dockerfile`.
- Контейнер завершается с кодом 137: не хватает памяти, освободите ресурсы Docker.
