# kafka_consumer_offsets_internals: apache/kafka 4.3.2 (образ из compose.yaml), Python stdlib. Реальный брокер, не модель.
# Граничный случай: --shift-by с выходом за диапазон; офсет подгоняется к доступному краю.
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))

import kcli

kcli.wait_ready()

print("--- ставим группу на конец (--to-latest --execute)")
kcli.reset("--to-latest", "--execute")
rows = kcli.describe()
ends = {p: r[1] for p, r in rows.items()}
if any((r[0] != r[1]) for r in rows.values()):
    kcli.fail("после --to-latest CURRENT-OFFSET должен равняться LOG-END-OFFSET")
print(f"конечные офсеты: {ends}")

print("--- --shift-by 15 от конца: должно подогнаться к LOG-END-OFFSET")
up = kcli.reset("--shift-by", "15")
for p, e in ends.items():
    print(f"партиция {p}: конец={e}, NEW-OFFSET={up.get(p)}")
if up != ends:
    kcli.fail("сдвиг вперёд должен упереться в конец")

print("--- --shift-by -1000 от конца: должно подогнаться к началу (0)")
down = kcli.reset("--shift-by", "-1000")
for p in ends:
    print(f"партиция {p}: NEW-OFFSET={down.get(p)}")
if set(down.values()) != {0}:
    kcli.fail("сдвиг назад должен упереться в начало")
print("OK: офсеты вне диапазона подгоняются к краям")
