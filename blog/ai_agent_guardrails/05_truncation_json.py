# pydantic==2.14.4, sqlite3 из stdlib; демо 5: обрезка ответа по символам против структурной
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from agent import guardrails as g  # noqa: E402

db = g.create_demo_db("data/demo05.db")
conn = g.open_readonly(db)
result = g.find_customers(conn, g.FindCustomersArgs(name="Ivanov"))
conn.close()

raw = json.dumps({"result": result}, ensure_ascii=False)
print(f"полный ответ: {len(result)} записей, {len(raw)} символов, {g.human_size(len(raw.encode()))}")
print(f"лимит MAX_TOOL_RESULT_CHARS = {g.MAX_TOOL_RESULT_CHARS}")

rc = 0
cut = g.truncate_chars(raw)
try:
    json.loads(cut)
    print("по символам: JSON валиден (неожиданно)")
    rc = 1
except json.JSONDecodeError as e:
    print(f"по символам: JSONDecodeError: {e}")
    print(f"  хвост: ...{cut[-40:]}")

ok = g.truncate_structured(result)
parsed = json.loads(ok)
print(f"структурно: {len(ok)} символов, {g.human_size(len(ok.encode()))}, returned={parsed['returned']} из total={parsed['total']}, truncated={parsed['truncated']}")
if len(ok) > g.MAX_TOOL_RESULT_CHARS:
    rc = 1
sys.exit(rc)
