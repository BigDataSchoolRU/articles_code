# dbt-core 1.11.2 + dbt-duckdb 1.10.0; сценарий: --defer против --defer --favor-state; написан для статьи, пин на стенде не подтверждён
import re
import sys
sys.dont_write_bytecode = True
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.dbtlab import setup, prod_baseline, modify_int, dbt, compiled, need

proj = setup("06_favor")
prod_baseline(proj)
# в ci уже есть своя stg_orders (например, от прошлой ветки)
rc, _, _ = dbt(proj, "run", "--select", "stg_orders", "--defer", "--state", "prod-artifacts", "--target", "ci")
need(rc == 0, "ci.stg_orders собрана")
modify_int(proj)

res = {}
for label, extra in (("defer", []), ("favor-state", ["--favor-state"])):
    rc, _, _ = dbt(proj, "compile", "--select", "int_orders_enriched", "--defer",
                   "--state", "prod-artifacts", "--target", "ci", *extra)
    need(rc == 0, f"compile с {label} прошёл")
    sql = compiled(proj, "int_orders_enriched", "int")
    m = re.search(r'"(\w+)"\."stg_orders"', sql)
    res[label] = m.group(1) if m else None
    print(f"{label}: stg_orders -> схема {res[label]}")

need(res["defer"] == "ci", "--defer берёт объект из ci, раз он там есть")
need(res["favor-state"] == "prod", "--favor-state берёт объект из манифеста prod")
