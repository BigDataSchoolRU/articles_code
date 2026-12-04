# RUNBOOK: Agent Skills

Проверено 2026-12-04 на Ubuntu 24.04 x86_64, Python 3.12.3, skills-ref 0.1.1, tiktoken 0.14.0.

Что нужно:

- Python 3.10 или новее;
- интернет на первом запуске: tiktoken один раз скачивает словарь токенизатора;
- ключи API, Docker и GPU не нужны, модель не вызывается.

## 1. Окружение

```bash
cd agent_skills
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
agentskills --version
```

Ожидаемо: `agentskills, version 0.1.1`.

Пакет называется `skills-ref`, а команду он ставит под именем `agentskills`. Если в
документации встретите `skills-ref validate`, это та же проверка: `agentskills validate`.

## 2. Валидация навыков

```bash
./validate_demo.sh
```

Скрипт проверяет два корректных навыка и пять испорченных копий. Испорченные собираются во
временном каталоге и удаляются в конце. Ожидаемо:

```
Valid skill: skills/csvprofile
код возврата: 0
...
  - Directory name 'csv-profile' must match skill name 'csvprofile'
  - Skill name 'CsvProfile' must be lowercase
  - Description exceeds 1024 character limit (1189 chars)
  - Unexpected fields in frontmatter: disable-model-invocation, when_to_use. ...
...
Valid skill: /tmp/.../claude-helper
```

Шаг прошёл, если у двух навыков из `skills/` код возврата 0, а у копий 3-6 код 1.

Копия 6 добавляет поля Claude Code `when_to_use` и `disable-model-invocation`. Claude Code их
понимает, но в спецификации их нет, поэтому эталонный валидатор отвергает такой навык.

Копия 7 с именем `claude-helper` валидатор проходит. Запрет на слова `claude` и `anthropic`
в имени действует на платформе Claude, а не в спецификации.

В разделе 2 скрипт печатает блок `<available_skills>`. Это и есть уровень 1: при старте агент
видит только имя, описание и путь к `SKILL.md`.

`read-properties` печатает JSON с кириллицей в виде `\uXXXX`, это поведение CLI 0.1.1, данные
при этом верные.

## 3. Уровни загрузки

```bash
python disclosure.py
```

Ожидаемо, цифры в токенах `o200k_base`:

```
  весь блок <available_skills>, 2 навыка   758 симв.    205 ток.
  тело SKILL.md без шапки                  918 симв.    257 ток.
  references/checks.md, если есть метки !     1722 симв.    501 ток.
  код scripts/profile.py (в контекст не идёт) 2371 симв.    686 ток.
  вывод scripts/profile.py (идёт в контекст)   530 симв.    161 ток.
...
  файл orders_10k.csv целиком            387637 симв. 211841 ток.
  вывод scripts/profile.py по нему          486 симв.    157 ток.
```

Шаг прошёл, если вывод скрипта на выгрузке 10 тыс. строк остаётся порядка сотни-двух токенов,
а сам файл занимает сотни тысяч.

У Claude свой токенизатор, он не опубликован. Цифры показывают соотношение уровней, а не
точный расход контекста конкретной модели.

## 4. Навык в своём агенте

Папку `skills/csvprofile` можно положить туда, где агент ищет навыки. Для Claude Code это
`~/.claude/skills/csvprofile/` (личные) или `.claude/skills/csvprofile/` в проекте. Затем
попросите агента проверить `assets/orders_sample.csv` перед загрузкой.

## Если не так

- `agentskills: command not found`: не активирован venv, выполните `. .venv/bin/activate`.
- `skills-ref: command not found`: команды с таким именем нет, используйте `agentskills`.
- `disclosure.py` падает на загрузке `o200k_base`: нет интернета на первом запуске.
  Запустите один раз с сетью, дальше словарь берётся из кэша.
- Валидатор пишет `Directory name ... must match skill name`: имя папки должно посимвольно
  совпадать с полем `name`.
