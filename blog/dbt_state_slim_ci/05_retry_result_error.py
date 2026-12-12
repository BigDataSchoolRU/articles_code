# dbt-core 1.11.2 + dbt-duckdb 1.10.0; сценарий: сломанная модель и повтор через result:error+; написан для статьи, пин на стенде не подтверждён
import shutil
import sys
sys.dont_write_bytecode = True
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.dbtlab import setup, prod_baseline, modify_int, dbt, ls_names, need

proj = setup("05_retry")
prod_baseline(proj)
modify_int(proj)
mart = proj / "models" / "mart" / "mart_customer_revenue.sql"
good = mart.read_text()
# ломаем витрину: несуществующая колонка
mart.write_text(good.replace("sum(amount)", "sum(amount_typo)"))
print("сломана models/mart/mart_customer_revenue.sql")

rc, _, _ = dbt(proj, "build", "--select", "state:modified+", "--defer", "--state", "prod-artifacts", "--target", "ci")
need(rc != 0, "первый slim build упал, как задумано")

# state для повтора: prod manifest + run_results.json упавшего прогона
st = proj / "ci-state"
st.mkdir(exist_ok=True)
shutil.copy(proj / "prod-artifacts" / "manifest.json", st / "manifest.json")
shutil.copy(proj / "target" / "run_results.json", st / "run_results.json")
print("ci-state/ = prod manifest.json + run_results.json упавшего запуска")

rc, out, _ = dbt(proj, "ls", "--select", "result:error+", "--state", "ci-state", "--output", "name")
names = ls_names(out)
print(f"result:error+: {sorted(names)}")
need("mart_customer_revenue" in names and "int_orders_enriched" not in names, "result:error+ выбирает только упавшую модель и её тесты")

mart.write_text(good)
print("витрина исправлена")
rc, _, _ = dbt(proj, "build", "--select", "result:error+", "--defer", "--state", "ci-state", "--target", "ci")
need(rc == 0, "повтор через result:error+ прошёл")
