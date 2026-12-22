# 01_generate_parquet.py: duckdb==2.0.1. Сценарий по документации расширения tpch (dbgen, tpch_queries, tpch_answers); выгрузка в Parquet своя.
# Базовый путь: dbgen SF 1, сверка PRAGMA tpch(4), COPY 8 таблиц в Parquet, дамп 22 запросов и эталонов.
import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "lib"))
from tpch_common import (DATA_DIR, TABLES, Q4_EXPECTED, THREADS, fmt_size, fail, clean,
                         QUERIES_JSON, ANSWERS_JSON)

import duckdb

print(f"duckdb {duckdb.__version__}")
con = duckdb.connect()
con.execute(f"SET threads={THREADS}")

# Расширению tpch при первом запуске нужна сеть (INSTALL/autoload)
try:
    con.execute("INSTALL tpch")
    con.execute("LOAD tpch")
except Exception as e:
    fail(f"не удалось установить расширение tpch (нужна сеть): {e}")

t0 = time.perf_counter()
con.execute("CALL dbgen(sf = 1)")
print(f"dbgen sf=1: {time.perf_counter() - t0:.1f} с")

for t in TABLES:
    n = con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
    print(f"таблица {t}: {n} строк")

# Контрольная выдача Q4 через PRAGMA tpch(4)
rows = con.execute("PRAGMA tpch(4)").fetchall()
got = [int(r[1]) for r in rows]
print(f"PRAGMA tpch(4): {got}, ожидалось {Q4_EXPECTED}")
if got != Q4_EXPECTED:
    fail("PRAGMA tpch(4) не совпал с контрольной выдачей")

# Выгрузка: каталог на таблицу, файлы до 32 МБ, чтобы Spark мог читать их параллельно
if DATA_DIR.exists():
    shutil.rmtree(DATA_DIR)
DATA_DIR.mkdir(parents=True)
total = 0
for t in TABLES:
    out = DATA_DIR / t
    try:
        con.execute(f"COPY (SELECT * FROM {t}) TO '{out}' (FORMAT parquet, FILE_SIZE_BYTES '32MB')")
    except Exception as e:
        fail(f"COPY {t}: {e}")
    files = sorted(out.glob("*.parquet"))
    size = sum(f.stat().st_size for f in files)
    total += size
    print(f"{out}: файлов {len(files)}, {fmt_size(size)}")
print(f"Parquet всего: {fmt_size(total)}")

# Тексты 22 запросов и эталоны для SF 1 сохраняем, дальше расширение не нужно
queries = {int(n): q for n, q in con.execute("SELECT query_nr, query FROM tpch_queries()").fetchall()}
answers = {int(n): a for n, a in con.execute(
    "SELECT query_nr, answer FROM tpch_answers() WHERE scale_factor = 1").fetchall()}
if len(queries) != 22:
    fail(f"в tpch_queries() {len(queries)} запросов вместо 22")
if len(answers) != 22:
    fail(f"в tpch_answers() для SF 1 {len(answers)} эталонов вместо 22")
QUERIES_JSON.write_text(json.dumps(queries, ensure_ascii=False), encoding="utf-8")
ANSWERS_JSON.write_text(json.dumps(answers, ensure_ascii=False), encoding="utf-8")
print(f"сохранено: {QUERIES_JSON}, {ANSWERS_JSON}")
print("OK")
