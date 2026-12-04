# Agent Skills

Код к статье [Agent Skills](https://bigdataschool.ru/wiki/agent_skills/).

Навык по открытому формату [Agent Skills](https://agentskills.io/specification): папка с
`SKILL.md`, скриптом, справочником и данными. Проверка эталонным валидатором `skills-ref` и
подсчёт того, сколько навык занимает в контексте агента на каждом из трёх уровней загрузки.
Модель не вызывается, ключи API не нужны.

## Состав

| Файл | Что делает |
|---|---|
| `skills/csvprofile/SKILL.md` | навык-пример: шапка `name`, `description`, `license`, `compatibility`, `metadata` и инструкции |
| `skills/csvprofile/scripts/profile.py` | профилировщик CSV на стандартной библиотеке, его агент запускает, а не читает |
| `skills/csvprofile/references/checks.md` | справочник по помеченным колонкам, читается только по необходимости |
| `skills/csvprofile/assets/orders_sample.csv` | учебная выгрузка заказов с пропусками, дублем и `n/a` |
| `skills/sqlstyle/SKILL.md` | минимальный навык: один файл без каталогов |
| `validate_demo.sh` | `agentskills validate`, `read-properties`, `to-prompt` на двух навыках и пяти испорченных копиях |
| `disclosure.py` | токены на уровнях 1, 2 и 3, вывод скрипта против его кода, выгрузка 10 тыс. строк |
| `requirements.txt` | `skills-ref` 0.1.1, `tiktoken` 0.14.0 |
| `RUNBOOK.md` | пошаговый прогон с ожидаемым выводом |

## Окружение

Python 3.10+, доступ в интернет при первом запуске `disclosure.py` (tiktoken скачивает
словарь `o200k_base`).

## Как запустить

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
./validate_demo.sh
python disclosure.py
```

Подробности и ожидаемый вывод в [RUNBOOK.md](RUNBOOK.md).
