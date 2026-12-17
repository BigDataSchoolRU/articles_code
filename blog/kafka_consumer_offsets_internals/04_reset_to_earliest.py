# kafka_consumer_offsets_internals: apache/kafka 4.3.2 (образ из compose.yaml), Python stdlib. Реальный брокер, не модель.
# Сценарий: --reset-offsets --to-earliest: dry-run (по умолчанию), затем --execute --export, затем --describe.
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))

import kcli

kcli.wait_ready()

print("--- до сброса")
before = kcli.describe()
if sum(r[0] or 0 for r in before.values()) != 40:
    kcli.fail("ожидали сумму CURRENT-OFFSET = 40: выполните 02_commit_and_describe.py")

print("--- dry-run (режим по умолчанию, ничего не меняет)")
plan = kcli.reset("--to-earliest")
if set(plan.values()) != {0}:
    kcli.fail("dry-run должен предлагать офсет 0")

print("--- после dry-run офсеты не тронуты")
mid = kcli.describe()
if sum(r[0] or 0 for r in mid.values()) != 40:
    kcli.fail("dry-run изменил офсеты")

print("--- --execute --export")
kcli.reset("--to-earliest", "--execute", "--export")

print("--- после --execute")
after = kcli.describe()
if sum(r[0] or 0 for r in after.values()) != 0:
    # на случай, если --export в связке не применил сброс, выполняем обычный --execute
    print("--export не применил сброс, повторяем с одним --execute")
    kcli.reset("--to-earliest", "--execute")
    after = kcli.describe()
lag = sum(r[2] or 0 for r in after.values())
print(f"суммарный LAG после сброса: {lag}")
if lag != 100:
    kcli.fail("ожидали LAG = 100")
print("OK: группа сброшена на начало")
