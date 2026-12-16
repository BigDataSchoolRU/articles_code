# RUNBOOK: обучение модели на scikit-learn (machine learning)

Пример обучает LogisticRegression и DecisionTreeClassifier на датасете digits и показывает разрыв точности на train и test.

## Окружение

- Docker 24+ и Docker Compose v2 (`docker compose version`).
- Доступ в интернет: образ `python:3.12.8-slim` и пакет `scikit-learn==1.7.2` из PyPI.
- Около 2 ГБ свободной памяти. Порты не публикуются.
- Файлы в одной папке: `compose.yaml`, `requirements.txt`, `train_demo.py`. Команды выполняйте из этой папки.

## Шаг 1. Поднять стенд

```bash
docker compose -p wiki-machine_learning up -d --wait
```

Контейнер ставит scikit-learn и становится healthy. Команда завершается без ошибки, `docker compose -p wiki-machine_learning ps` показывает сервис `python` в состоянии healthy.

## Шаг 2. Скопировать демо в контейнер

```bash
docker compose -p wiki-machine_learning cp train_demo.py python:/app/train_demo.py
```

Команда завершается без вывода и с кодом 0. Папка с файлами не монтируется в контейнер, файл копируется явно.

## Шаг 3. Запустить обучение

```bash
docker compose -p wiki-machine_learning exec -T python python /app/train_demo.py
```

В выводе:

- версия scikit-learn и форма данных `X (1797, 64)`;
- `coef_` формы `(10, 64)`: параметры обученной модели;
- accuracy LogisticRegression на train и test (близки друг к другу);
- accuracy дерева без `max_depth`: на train 1.0000, на test заметно ниже, это переобучение;
- дерево с `max_depth=5` для сравнения;
- размер сохранённого joblib-файла в КБ и совпадение accuracy после загрузки.

Шаг прошёл, если скрипт завершился с кодом 0 и в выводе есть строка `разрыв=` для дерева. Точные числа сверяйте со своим прогоном.

## Шаг 4. Остановить стенд

```bash
docker compose -p wiki-machine_learning down -v
```

Контейнер и тома удалены.

## Если не так

- `docker: command not found`: установите Docker.
- `up --wait` висит или завершается по таймауту: проверьте `docker compose -p wiki-machine_learning logs python`. Обычно pip не достучался до PyPI.
- `No matching distribution found for scikit-learn==1.7.2`: версия недоступна для вашего образа. Подберите актуальную в `compose.yaml` и `requirements.txt` (версия указана в обоих местах) и перезапустите.
- `cp` или `exec` пишет, что контейнер не запущен: выполните шаг 1 заново.
- `can't open file '/app/train_demo.py'`: пропущен шаг 2.
- Числа accuracy отличаются от статьи: другая версия scikit-learn или другой `random_state`. Качественная картина (дерево на train 1.0, на test ниже) сохраняется.
