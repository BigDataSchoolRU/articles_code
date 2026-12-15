# sqlite3 из stdlib; демо 2: read-only подключение через URI mode=ro и uri=True, собственный код
import sqlite3
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from agent import guardrails as g  # noqa: E402

print(f"sqlite3.sqlite_version = {sqlite3.sqlite_version}")
db = g.create_demo_db("data/demo02.db")
rc = 0

# 1) read-only соединение: чтение работает, запись падает
conn = g.open_readonly(db)
print("orders:", conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0])
try:
    conn.execute("DELETE FROM orders")
    print("ОШИБКА: запись через mode=ro прошла")
    rc = 1
except sqlite3.OperationalError as e:
    print(f"mode=ro, uri=True: DELETE -> OperationalError: {e}")
conn.close()

# 2) граничный случай: та же строка без uri=True — URI не разбирается
try:
    bad = sqlite3.connect("file:data/demo02.db?mode=ro")
    bad.execute("CREATE TABLE IF NOT EXISTS t(x)")
    bad.close()
    created = sorted(p.name for p in Path(".").glob("file:*"))
    print(f"без uri=True: защита не сработала, создан отдельный файл: {created}")
    for p in Path(".").glob("file:*"):
        p.unlink()
except sqlite3.Error as e:
    print(f"без uri=True: {type(e).__name__}: {e}")

# 3) данные целы
conn = sqlite3.connect(db)
n = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
conn.close()
print(f"после попытки DELETE строк в orders: {n}")
if n == 0:
    rc = 1
sys.exit(rc)
