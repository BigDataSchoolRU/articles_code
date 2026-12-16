# ClickHouse 26.8.62.8, requests 2.32.5. Сгенерировано по брифу, до квитанционного прогона не запускалось.
import sys

sys.dont_write_bytecode = True
import json

from lib.ch import q, show, wait_ready

wait_ready()
show("версия сервера", "SELECT version()")

# Таблица: тип JSON с тремя typed paths, остальные пути динамические
q("DROP TABLE IF EXISTS logs SYNC")
ddl = """
CREATE TABLE logs
(
    id UInt64,
    ts DateTime,
    doc JSON(level String, msg String, status UInt16)
)
ENGINE = MergeTree
ORDER BY id
"""
print(ddl.strip())
q(ddl)

WORDS = ["connection", "timeout", "retry", "upstream", "closed", "reset", "query",
         "slow", "cache", "miss", "flush", "queue", "full"]
LEVELS = ["INFO", "WARN", "ERROR"]
N = 100_000

# Детерминированная генерация строк. Редкий токен deadlock лежит кучно (id 70000..70019),
# чтобы text-индекс мог пропустить почти все гранулы. Каждая 50-я строка имеет status='n/a',
# это значение не приводится к UInt16.
lines = []
invalid = 0
for n in range(N):
    if 70000 <= n < 70020:
        msg = f"deadlock detected in transaction {n}"
    else:
        a, b, c = WORDS[(n * 7) % 13], WORDS[(n * 5 + 3) % 13], WORDS[(n * 11 + 1) % 13]
        msg = f"{a} {b} {c} on shard {n % 8}"
        if n % 10 == 0:
            msg += " timeout"
    if n % 50 == 0:
        status = "n/a"
        invalid += 1
    else:
        status = 100 + (n % 5) * 100
    doc = {"level": LEVELS[n % 3], "msg": msg, "status": status,
           "host": f"node{n % 4}", "extra": {"shard": n % 8}}
    lines.append(json.dumps({"id": n, "ts": 1760000000 + n, "doc": doc}, ensure_ascii=False))
body = "\n".join(lines).encode("utf-8")
print(f"сгенерировано строк: {len(lines)}, с невалидным status: {invalid}, размер тела {len(body) / 1048576:.2f} МиБ")

# skip_invalid=1: невалидный typed path пропускается, строка вставляется
q("INSERT INTO logs FORMAT JSONEachRow",
  settings={"type_json_skip_invalid_typed_paths": 1}, data=body)

show("число строк", "SELECT count() FROM logs")
show("строки, где status пропущен (значение по умолчанию 0)",
     "SELECT count() FROM logs WHERE doc.status = 0")
show("пути документа (typed + динамические)",
     "SELECT arraySort(groupUniqArrayArray(JSONAllPaths(doc))) FROM logs")
show("пример строк", "SELECT id, doc FROM logs WHERE id IN (1, 50, 70000) ORDER BY id FORMAT TSV")
print("OK: таблица создана и загружена")
