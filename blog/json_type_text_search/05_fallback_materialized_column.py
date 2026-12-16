# ClickHouse 26.8.62.8, requests 2.32.5. Сгенерировано по брифу, до квитанционного прогона не запускалось.
import sys

sys.dont_write_bytecode = True
from lib.ch import q, show, wait_ready

wait_ready()

existing = q("SELECT count() FROM system.data_skipping_indices "
             "WHERE table = 'logs' AND name = 'idx_msg'").strip()
if existing != "0":
    print("индекс idx_msg уже создан в демо 04, запасной вариант не нужен")
    show("индексы", "SELECT name, type, expr FROM system.data_skipping_indices "
                    "WHERE table = 'logs' FORMAT TSVWithNames")
    print("OK")
    raise SystemExit(0)

# Запасной вариант: материализованная колонка над путём JSON и text-индекс на ней
print("прямого индекса нет, строим материализованную колонку msg_text")
q("ALTER TABLE logs ADD COLUMN IF NOT EXISTS msg_text String MATERIALIZED doc.msg")
q("ALTER TABLE logs MATERIALIZE COLUMN msg_text SETTINGS mutations_sync = 2")
show("проверка колонки", "SELECT id, msg_text FROM logs WHERE id IN (1, 70000) ORDER BY id FORMAT TSV")

add = "ALTER TABLE logs ADD INDEX idx_msg msg_text TYPE text(tokenizer = splitByNonAlpha)"
print(add)
q(add)
q("ALTER TABLE logs MATERIALIZE INDEX idx_msg SETTINGS mutations_sync = 2")
show("индексы пропуска", "SELECT name, type, expr FROM system.data_skipping_indices "
                        "WHERE table = 'logs' FORMAT TSVWithNames")
print("OK: индекс на материализованной колонке создан")
