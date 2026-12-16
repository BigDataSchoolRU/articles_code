# ClickHouse 26.8.62.8, requests 2.32.5. Сгенерировано по брифу, до квитанционного прогона не запускалось.
import sys

sys.dont_write_bytecode = True
from lib.ch import ChError, q, show, wait_ready

wait_ready()

# Пробуем text-индекс прямо на строковом пути JSON. Результат (принят или отклонён) фиксируем как есть.
q("ALTER TABLE logs DROP INDEX IF EXISTS idx_msg")
add = "ALTER TABLE logs ADD INDEX idx_msg doc.msg TYPE text(tokenizer = splitByNonAlpha)"
print(add)
accepted = False
try:
    q(add)
    accepted = True
    print("ADD INDEX на doc.msg: принят")
except ChError as e:
    print(f"ADD INDEX на doc.msg: отклонён: {e}")

if accepted:
    try:
        q("ALTER TABLE logs MATERIALIZE INDEX idx_msg SETTINGS mutations_sync = 2")
        print("MATERIALIZE INDEX: выполнен")
    except ChError as e:
        print(f"MATERIALIZE INDEX: ошибка: {e}")
        accepted = False
        try:
            q("ALTER TABLE logs DROP INDEX IF EXISTS idx_msg")
        except ChError as e2:
            print(f"DROP INDEX: ошибка: {e2}")

show("индексы пропуска после попытки",
     "SELECT name, type, expr FROM system.data_skipping_indices WHERE table = 'logs' FORMAT TSVWithNames")
print(f"РЕЗУЛЬТАТ: прямой индекс по пути JSON {'работает' if accepted else 'не принят, нужен запасной вариант'}")
