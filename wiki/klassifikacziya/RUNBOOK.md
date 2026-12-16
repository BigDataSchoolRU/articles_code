# RUNBOOK: классификатор на стенде

Пример сравнивает правило по внешнему признаку, LinearDiscriminantAnalysis (на одном и на четырёх признаках) и небольшую нейросеть MLPClassifier на встроенном датасете iris.

## Окружение

- Docker Engine с плагином Compose v2 (`docker compose version` работает).
- Доступ в интернет из контейнера, чтобы `pip` скачал scikit-learn.
- Свободно около 2 ГБ памяти под контейнер.
- Версии в примере: образ `python:3.12.8-slim`, `scikit-learn==1.6.1` (указан в `command` в `compose.yaml`). Они выбраны без сверки с release notes; если тег или версия недоступны, возьмите ближайшие актуальные и поправьте `compose.yaml`.

В каталоге должны лежать: `compose.yaml`, `classification_demo.py`. Каталог в контейнер не монтируется: скрипт копируется отдельным шагом.

## Шаг 1. Поднять контейнер

```bash
docker compose -p wiki-klassifikacziya up -d --wait
```

Вывод: сервис `app` в состоянии `Healthy`. Шаг прошёл, если команда вернула код 0. Первый запуск занимает до минуты: ставится scikit-learn.

## Шаг 2. Скопировать демо в контейнер

```bash
docker compose -p wiki-klassifikacziya cp classification_demo.py app:/app/classification_demo.py
```

Вывод: пустой или строка о копировании. Шаг прошёл, если код возврата 0.

## Шаг 3. Запустить демо

```bash
docker compose -p wiki-klassifikacziya exec -T app /usr/local/bin/python classification_demo.py
```

В выводе:

- строка про датасет: 150 объектов, 4 признака, 3 класса;
- четыре блока с `accuracy` и матрицей ошибок 3x3: правило, LDA на одном признаке, LDA на четырёх, MLP;
- финальная строка про пороги, заданные человеком, и границы, полученные из данных.

Шаг прошёл, если код возврата 0 и у каждого блока есть матрица. Значения accuracy зависят от версий; смотрите на разницу механизмов, а не на точные цифры.

## Шаг 4. Сравнить механизмы

Смотрите на блок «Правило»: он не использует обучающую выборку. В блоках LDA и MLP границы классов вычислены из `X_tr, y_tr`. Одномерный LDA обычно путает versicolor и virginica чаще, чем модель на четырёх признаках.

## Шаг 5. Остановить стенд

```bash
docker compose -p wiki-klassifikacziya down -v
```

Шаг прошёл, если контейнер и сеть проекта удалены.

## Если не так

- `pull access denied` или тег не найден: проверьте тег образа на Docker Hub и поправьте `compose.yaml`.
- Сервис не становится `Healthy`: смотрите `docker compose -p wiki-klassifikacziya logs app`. Чаще всего `pip` не достучался до интернета или версия scikit-learn не существует.
- `No such file: classification_demo.py` на шаге 2: запускайте команды из каталога с `compose.yaml` и `classification_demo.py`.
- `can't open file '/app/classification_demo.py'` на шаге 3: пропущен шаг 2.
- `ConvergenceWarning` у MLPClassifier: увеличьте `max_iter` в скрипте и повторите шаги 2 и 3.
- Не хватает памяти (контейнер убит): освободите ОЗУ на хосте; лимит контейнера 2 ГБ.
