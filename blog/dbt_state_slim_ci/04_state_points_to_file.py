# dbt-core 1.11.2 + dbt-duckdb 1.10.0; граничный случай: --state указывает на файл manifest.json; написан для статьи, пин на стенде не подтверждён
import sys
sys.dont_write_bytecode = True
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.dbtlab import setup, prod_baseline, modify_int, dbt, ls_names

proj = setup("04_state_file")
prod_baseline(proj)
modify_int(proj)

# ошибка из CI: путь к файлу вместо каталога
rc, out, _ = dbt(proj, "ls", "--select", "state:modified+", "--state", "prod-artifacts/manifest.json",
                 "--resource-type", "model", "--output", "name")
names = ls_names(out)
expected = {"int_orders_enriched", "mart_customer_revenue"}
print(f"наблюдено: rc={rc}, выбрано {sorted(names)}")
if rc != 0:
    print("OK: dbt отказался работать с --state, указывающим на файл")
    sys.exit(0)
if names != expected:
    print("OK: dbt не упал, но выборка неверная: сравнение с манифестом не произошло")
    sys.exit(0)
print("ОШИБКА: ловушка не воспроизвелась, выборка совпала с правильной")
sys.exit(1)
