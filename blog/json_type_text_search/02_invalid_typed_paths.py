# ClickHouse 26.8.62.8, requests 2.32.5. Сгенерировано по брифу, до квитанционного прогона не запускалось.
import sys

sys.dont_write_bytecode = True
import json

from lib.ch import ChError, q, show, wait_ready

wait_ready()

q("DROP TABLE IF EXISTS logs_typed SYNC")
q("CREATE TABLE logs_typed (id UInt32, doc JSON(status UInt16, msg String)) "
  "ENGINE = MergeTree ORDER BY id")

rows = [
    {"id": 1, "doc": {"status": 200, "msg": "ok"}},
    {"id": 2, "doc": {"status": "n/a", "msg": "bad status value"}},
    {"id": 3, "doc": {"status": 500, "msg": "server error"}},
]
body = "\n".join(json.dumps(r) for r in rows).encode()
print("вставляем 3 строки, у второй status='n/a' (не UInt16)")

# type_json_skip_invalid_typed_paths = 0: ожидаем ошибку
print("--- type_json_skip_invalid_typed_paths = 0")
failed = False
try:
    q("INSERT INTO logs_typed FORMAT JSONEachRow",
      settings={"type_json_skip_invalid_typed_paths": 0}, data=body)
    print("вставка прошла без ошибки")
except ChError as e:
    failed = True
    print(f"ошибка (ожидаемо): {e}")
show("строк в таблице после попытки", "SELECT count() FROM logs_typed")

# type_json_skip_invalid_typed_paths = 1: поле пропускается
print("--- type_json_skip_invalid_typed_paths = 1")
q("INSERT INTO logs_typed FORMAT JSONEachRow",
  settings={"type_json_skip_invalid_typed_paths": 1}, data=body)
show("содержимое",
     "SELECT id, doc.status, doc.msg FROM logs_typed ORDER BY id FORMAT TSVWithNames")

cnt = int(q("SELECT count() FROM logs_typed").strip())
st = q("SELECT doc.status FROM logs_typed WHERE id = 2").strip()
print(f"наблюдение: ошибка при 0 = {failed}, строк после вставки при 1 = {cnt}, status строки 2 = {st}")
if cnt < 3:
    raise SystemExit("строка с невалидным status не вставлена при skip_invalid=1")
print("OK")
