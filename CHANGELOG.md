# Changelog

Формат: [Keep a Changelog](https://keepachangelog.com/ru/1.1.0/), версии по [SemVer](https://semver.org/lang/ru/).
Репо демо-кода: версия описывает структуру и правила репо, а не отдельные демо (их история — `git log -- wiki/<slug>`).

## [Unreleased]

### Добавлено
- `airflow_course/article09`: код урока 9 (Airflow и ClickHouse) восстановлен по тексту статьи, стенд прогнан.
- `openrouter/article02`, `article04`, `article05`: страницы-указатели на папки `02_provider_routing`, `04_n8n`,
  `05_tool_calling`. На старые адреса ведут ссылки вышедших статей.

### Изменено
- `ops/selfcheck.sh`: README.md в папке демо не обязателен, RUNBOOK.md и строка в оглавлении обязательны.

### Исправлено
- Проверен код всех каталогов чтением, без запуска. Исправлены DAG уроков 4, 7 и 8 курса Airflow (отличия от
  статей в `airflow_course/README.md`), версия драйвера в `starrocks_articles/05-federation`, расчёт
  среднего балла в `wiki/llm_evaluation`, пропущенные зависимости и шаги в RUNBOOK.
- Из RUNBOOK четырёх статей блога убран шаг с `selfcheck.py`: этого файла в репо нет.
- `dataset_gen.ipynb` приведён к формату Jupyter, раньше в файле лежал обычный Python.
- Удалены `.pyc`; `ops/selfcheck.sh` их не пропускает и проверяет все файлы Python без исключений.
- CI: shellcheck проверяет и скрипты без shebang (как bash), раньше падал на них с SC2148.
- В `wiki/README.md` 41 строка от конвейера статей приведена к виду таблицы со ссылками; убрана строка
  `continuous_training`, папки которой в репо нет.

## [1.0.0] — 2026-10-04

### Добавлено
- README с картой каталогов, AGENTS.md, RUNBOOK.md, ADR 0001 (облегчённый стандарт и отклонения),
  VERSION, `ops/selfcheck.sh`, CI (структура, py_compile, shellcheck, gitleaks), pre-commit хук gitleaks.

### Исправлено
- В оглавление `wiki/README.md` добавлены 5 пропущенных демо.
