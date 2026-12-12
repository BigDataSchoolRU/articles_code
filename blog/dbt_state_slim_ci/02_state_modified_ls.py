# dbt-core 1.11.2 + dbt-duckdb 1.10.0; сценарий: dbt ls по state:modified и его вариантам; написан для статьи, пин на стенде не подтверждён
import sys
sys.dont_write_bytecode = True
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.dbtlab import setup, prod_baseline, modify_int, dbt, ls_names, need

proj = setup("02_ls")
prod_baseline(proj)
modify_int(proj)

sel = {}
for s in ("state:modified", "state:modified+", "+state:modified+"):
    rc, out, _ = dbt(proj, "ls", "--select", s, "--state", "prod-artifacts",
                     "--resource-type", "model", "--output", "name")
    need(rc == 0, f"dbt ls {s} завершился успешно")
    sel[s] = ls_names(out)
    print(f"{s}: {sorted(sel[s])}")

need(sel["state:modified"] == {"int_orders_enriched"}, "state:modified видит только изменённую модель")
need(sel["state:modified+"] == {"int_orders_enriched", "mart_customer_revenue"}, "state:modified+ добавляет потомка")
need({"stg_orders", "stg_customers"} <= sel["+state:modified+"], "+state:modified+ добавляет предков")
need("mart_payment_methods" not in sel["+state:modified+"], "независимая ветка не выбрана")
