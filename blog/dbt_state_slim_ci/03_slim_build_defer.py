# dbt-core 1.11.2 + dbt-duckdb 1.10.0; сценарий: slim CI build с --defer, compiled SQL смотрит в prod; написан для статьи, пин на стенде не подтверждён
import re
import sys
sys.dont_write_bytecode = True
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import duckdb
from lib.dbtlab import setup, prod_baseline, modify_int, dbt, compiled, need

proj = setup("03_slim")
full_dt = prod_baseline(proj)
modify_int(proj)

# slim CI: только изменённое и потомки, остальные ref уходят в prod
rc, out, slim_dt = dbt(proj, "build", "--select", "state:modified+", "--defer",
                       "--state", "prod-artifacts", "--target", "ci")
need(rc == 0, "slim build в target ci прошёл")
print(f"полный build prod: {full_dt:.2f} с; slim build ci: {slim_dt:.2f} с (замер стенда, включая старт dbt)")

sql = compiled(proj, "int_orders_enriched", "int")
print("target/compiled/shop/models/int/int_orders_enriched.sql:")
print(sql)
need(re.search(r'"prod"\."stg_orders"', sql) is not None, "ref('stg_orders') разрешён в схему prod")

con = duckdb.connect(str(proj / "warehouse.duckdb"), read_only=True)
ci = sorted(r[0] for r in con.execute(
    "select table_name from information_schema.tables where table_schema='ci'").fetchall())
con.close()
print(f"объекты в схеме ci: {ci}")
need(ci == ["int_orders_enriched", "mart_customer_revenue"], "в ci собраны только две модели")
