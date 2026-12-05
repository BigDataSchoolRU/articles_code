# Synthetic data

Код к статье [Synthetic data](https://bigdataschool.ru/wiki/synthetic_data/).

## Состав

| Файл | Что делает |
|---|---|
| `compose.yaml` | контейнер `sdv` с лимитом памяти 2 ГБ, портов наружу нет |
| `Dockerfile` | образ на python:3.12.16-slim: CPU-сборка PyTorch и SDV |
| `requirements.txt` | sdv 2.2.0 |
| `generate_synthetic.py` | реальная таблица → метаданные → GaussianCopula → сэмплирование → диагностика, качество, проверки логики и утечки |
| `RUNBOOK.md` | пошаговый прогон с ожидаемым выводом |

## Окружение

Docker с Compose, Python 3.12.16 и SDV 2.2.0 в контейнере (лицензия BUSL-1.1), без GPU.

## Как запустить

```bash
docker compose -p wiki-synthetic_data up -d --build --wait
docker compose -p wiki-synthetic_data exec sdv python generate_synthetic.py
docker compose -p wiki-synthetic_data down -v
```
