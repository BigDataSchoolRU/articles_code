# Создаёт мини-проект dbt (jaffle_shop-подобный, 2 seed, 4 модели, тесты) и копирует DAG. dbt-core 1.12.8, dbt-duckdb 1.12.0. Написан для статьи.
import shutil
from pathlib import Path

files = {
    "dbt_project.yml": """name: jaffle_shop_mini
version: '1.0.0'
config-version: 2
profile: jaffle
model-paths: [models]
seed-paths: [seeds]
models:
  jaffle_shop_mini:
    staging:
      +materialized: view
    marts:
      +materialized: table
""",
    "profiles.yml": """jaffle:
  target: dev
  outputs:
    dev:
      type: duckdb
      path: "{{ env_var('DUCKDB_PATH') }}"
      threads: 1
""",
    "seeds/raw_customers.csv": "id,first_name,last_name\n1,Ann,Lee\n2,Bob,Kim\n3,Eva,Roy\n4,Max,Day\n5,Zoe,Fox\n",
    "seeds/raw_orders.csv": ("id,user_id,order_date,status\n1,1,2026-01-01,completed\n2,1,2026-01-05,shipped\n"
                             "3,2,2026-01-07,completed\n4,3,2026-01-09,returned\n5,3,2026-01-11,completed\n"
                             "6,4,2026-01-12,placed\n7,2,2026-01-15,completed\n8,5,2026-01-20,shipped\n"),
    "models/staging/stg_customers.sql": "select id as customer_id, first_name, last_name from {{ ref('raw_customers') }}\n",
    "models/staging/stg_orders.sql": "select id as order_id, user_id as customer_id, cast(order_date as date) as order_date, status from {{ ref('raw_orders') }}\n",
    "models/marts/customers.sql": """select c.customer_id, c.first_name, c.last_name,
       count(o.order_id) as number_of_orders, min(o.order_date) as first_order
from {{ ref('stg_customers') }} c
left join {{ ref('stg_orders') }} o using (customer_id)
group by 1, 2, 3
""",
    "models/marts/orders.sql": """select o.order_id, o.customer_id, o.order_date, o.status, c.first_name
from {{ ref('stg_orders') }} o
join {{ ref('stg_customers') }} c using (customer_id)
""",
    "models/schema.yml": """version: 2
models:
  - name: stg_customers
    columns:
      - name: customer_id
        data_tests: [unique, not_null]
  - name: stg_orders
    columns:
      - name: order_id
        data_tests: [unique, not_null]
      - name: status
        data_tests:
          - accepted_values:
              arguments:
                values: [placed, shipped, completed, returned]
  - name: customers
    columns:
      - name: customer_id
        data_tests: [unique, not_null]
  - name: orders
    columns:
      - name: order_id
        data_tests: [unique, not_null]
""",
}

root = Path("dbt_project")
# старый target с кешем разбора не переживает повторный запуск
shutil.rmtree(root / "target", ignore_errors=True)
for rel, text in files.items():
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    print(f"создан {p}")

Path("data").mkdir(exist_ok=True)

# DAG копируем в рабочий каталог: снимок кода только для чтения, Airflow пишет pycache
src = Path(__file__).parent / "dags"
dst = Path("airflow_dags")
shutil.copytree(src, dst, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
for p in sorted(dst.glob("*.py")):
    print(f"DAG {p}")
print("готово: проект и DAG на месте")
