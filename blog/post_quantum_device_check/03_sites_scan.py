# 03_sites_scan.py: по одному рукопожатию openssl s_client на сайт из stand/sites.txt; стенд в AWS Стокгольм, из России ответ может отличаться
import csv
import sys
from collections import Counter
from pathlib import Path

from lib.stand import probe, wait_ready

wait_ready()

# Предлагаем гибрид первым и X25519 запасным: если сервер гибрид не знает,
# он выберет X25519 и мы увидим это в одном рукопожатии, без повторов.
ts, rows = probe(["--groups", "X25519MLKEM768:X25519", "--timeout", "10",
                  "--file", "/work/sites.txt"], 600)
print(f"Замер: {ts}, из контейнера в AWS Стокгольм")
print(f"{'сайт':<22}{'статус':<22}{'группа или причина':<28}мс")
for r in rows:
    print(f"{r['host']:<22}{r['status']:<22}{r['group']:<28}{r['ms']}")

Path("data").mkdir(exist_ok=True)
with open("data/sites_result.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["host", "status", "group", "ms"], extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)

cnt = Counter(r["status"] for r in rows)
print("Итого:", ", ".join(f"{k}: {v}" for k, v in cnt.items()), "из", len(rows))
print("Таблица: data/sites_result.csv")

# если не ответил ни один сайт, это проблема сети стенда, а не результат
if not rows or cnt.get("нет ответа со стенда", 0) == len(rows):
    for r in rows[:3]:
        print(f"детали {r['host']}: {r.get('detail', '')}")
    print("ошибка: ни один сайт не ответил")
    sys.exit(1)
