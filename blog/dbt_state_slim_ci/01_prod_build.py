# dbt-core 1.11.2 + dbt-duckdb 1.10.0; сценарий: production-прогон и артефакт состояния; написан для статьи, пин на стенде не подтверждён
import sys
sys.dont_write_bytecode = True
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.dbtlab import setup, prod_baseline, need

proj = setup("01_prod")
# 1. полный build в схему prod
prod_baseline(proj)
# 2. артефакт для --state лежит в каталоге, а не сам по себе
art = proj / "prod-artifacts" / "manifest.json"
need(art.stat().st_size > 0, f"{art.as_posix()} не пуст ({art.stat().st_size} байт)")
