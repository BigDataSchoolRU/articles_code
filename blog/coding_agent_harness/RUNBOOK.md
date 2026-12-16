# RUNBOOK: coding agent harness с нуля на Python и LangGraph

## Окружение

- Python 3.10 или новее, доступ к PyPI для установки пакетов.
- Docker, ключи и переменные окружения не нужны: модель заменена скриптованной fake-моделью, внешних вызовов нет.
- Цифры о поведении реальной LLM этот прогон не даёт. Он проверяет логику цикла, состояния и подтверждений.

## Шаг 1. Установить зависимости

Создаём виртуальное окружение и ставим точные версии.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/pip show langgraph | head -2
```

В выводе `Name: langgraph` и `Version: 1.2.19`. Шаг прошёл, если версия совпала.

## Шаг 2. Голый цикл на чистом Python

```bash
.venv/bin/python 01_bare_loop.py
```

В выводе три блока: базовый сценарий (`шагов модели=3, остановка=final`), выход из песочницы (сообщение `ERROR: ValueError` в трассировке) и бесконечный цикл (`остановка=step_limit`). Шаг прошёл, если код возврата 0 и последняя строка `OK: остановка по лимиту max_steps=4`.

## Шаг 3. Тот же цикл на StateGraph

```bash
.venv/bin/python 02_langgraph_state.py
```

В выводе трассировка из 6 сообщений, число чекпоинтов тредa `t1` и строка `OK: GraphRecursionError при recursion_limit=6`. Шаг прошёл, если код возврата 0.

## Шаг 4. Подтверждение действий (approve, edit, reject)

```bash
.venv/bin/python 03_langgraph_hitl.py
```

В выводе для каждого треда строка `пауза: next=('tools',)` и payload с аргументами `write_file`, затем итог после возобновления. Файл `work/hitl/approve/report.txt` содержит исходный текст, `work/hitl/edit/report.txt` исправленный, в `work/hitl/reject/` файла нет. Последняя строка `OK: approve, edit, reject отработали`.

## Если не так

- `ModuleNotFoundError: langgraph`: запускайте через `.venv/bin/python`, а не системный интерпретатор.
- Не нашлась версия `langgraph==1.2.19`: версия взята из метки документации и требует сверки. Проверьте `pip index versions langgraph` и поправьте пин в `requirements.txt`.
- `ImportError` на `langgraph.types` или `langgraph.errors`: расположение имён зависит от версии, сверьтесь с документацией установленной версии.
- Нет пересечения с паузой (`ожидалась пауза`): проверьте, что граф собран с checkpointer и у вызовов один и тот же `thread_id`.
- Старые файлы мешают: удалите каталог `work/`, демо пересоздают его сами.
