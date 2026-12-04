# skills-ref 0.1.1, tiktoken 0.14.0 (кодировка o200k_base), прогнано на стенде 2026-12-04
"""Загрузка навыка по уровням (progressive disclosure) с подсчётом токенов.

Скрипт повторяет то, что делает агент, без вызова модели:
  уровень 1  при старте в системный промпт идут только name и description всех навыков;
  уровень 2  запрос совпал с description, агент читает тело SKILL.md;
  уровень 3  агент открывает справочник и запускает скрипт, в контекст идёт вывод.

Токены считаются токенизатором o200k_base. У Claude свой токенизатор, он не опубликован,
поэтому цифры ниже это порядок величин, а не точный счёт контекста Claude.
"""
import csv
import random
import subprocess
import sys
import tempfile
from pathlib import Path

import tiktoken
from skills_ref import read_properties, to_prompt
from skills_ref.parser import parse_frontmatter

HERE = Path(__file__).resolve().parent
SKILLS = [HERE / "skills" / "csvprofile", HERE / "skills" / "sqlstyle"]
SKILL = SKILLS[0]
enc = tiktoken.get_encoding("o200k_base")


def tokens(text: str) -> int:
    return len(enc.encode(text))


def row(label: str, text: str) -> int:
    n = tokens(text)
    print(f"  {label:<46}{len(text):>7} симв.{n:>7} ток.")
    return n


print("Уровень 1. Каталог навыков в системном промпте")
catalog = to_prompt(SKILLS)
level1 = row("весь блок <available_skills>, 2 навыка", catalog)
for d in SKILLS:
    p = read_properties(d)
    row(f"  из них {p.name}: name + description", p.name + p.description)

print("\nУровень 2. Запрос совпал, агент читает SKILL.md навыка csvprofile")
raw = (SKILL / "SKILL.md").read_text(encoding="utf-8")
_, body = parse_frontmatter(raw)
level2 = row("тело SKILL.md без шапки", body)
print(f"  строк в SKILL.md: {len(raw.splitlines())}")

print("\nУровень 3. Ресурсы по ссылке из тела")
ref = (SKILL / "references" / "checks.md").read_text(encoding="utf-8")
level3_ref = row("references/checks.md, если есть метки !", ref)
code = (SKILL / "scripts" / "profile.py").read_text(encoding="utf-8")
code_tokens = row("код scripts/profile.py (в контекст не идёт)", code)
# запускаем скрипт так же, как агент через bash, из папки навыка
out = subprocess.run(
    [sys.executable, "scripts/profile.py", "assets/orders_sample.csv"],
    cwd=SKILL, capture_output=True, text=True, check=True,
).stdout
level3_out = row("вывод scripts/profile.py (идёт в контекст)", out)
data = (SKILL / "assets" / "orders_sample.csv").read_text(encoding="utf-8")
row("учебный CSV, 12 строк, если читать его целиком", data)

print("\nВывод скрипта, который видит агент:")
print(out)

# тот же скрипт на выгрузке в 10 тыс. строк: файл растёт, вывод почти нет
random.seed(42)
with tempfile.TemporaryDirectory() as tmp:
    big = Path(tmp) / "orders_10k.csv"
    with big.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["order_id", "customer_id", "amount", "qty", "status", "created_at"])
        for i in range(10_000):
            amount = "" if random.random() < 0.03 else f"{random.uniform(-50, 3000):.2f}"
            w.writerow([100000 + i, f"C{random.randint(1, 800):04d}", amount,
                        random.randint(1, 5), random.choice(["new", "paid", "refund"]),
                        f"2026-11-{random.randint(1, 30):02d}"])
    big_out = subprocess.run(
        [sys.executable, "scripts/profile.py", str(big)],
        cwd=SKILL, capture_output=True, text=True, check=True,
    ).stdout
    print("Выгрузка 10 тыс. строк")
    row("файл orders_10k.csv целиком", big.read_text(encoding="utf-8"))
    row("вывод scripts/profile.py по нему", big_out)
    print()

print("Сколько навык занимает в контексте")
idle = level1
used = level1 + level2 + level3_ref + level3_out
everything = level1 + level2 + level3_ref + code_tokens
print(f"  навык не нужен в разговоре:          {idle:>6} ток.")
print(f"  навык сработал, справочник открыт:   {used:>6} ток.")
print(f"  всё содержимое папки в промпте сразу: {everything:>6} ток.")
