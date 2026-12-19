# Базовая линия: dbt build одной BashOperator-задачей. Airflow 3.4.1, dbt-core 1.12.8. Написан для статьи.
import os
from datetime import datetime

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

PROJECT = os.environ["DBT_PROJECT_DIR"]
DBT_BIN = os.environ["DBT_BIN"]
DUCKDB_PATH = os.environ["DUCKDB_PATH"]

with DAG(
    dag_id="bash_dbt_build_dag",
    schedule=None,
    start_date=datetime(2026, 1, 1),
    catchup=False,
) as dag:
    # весь проект: seed, run и test одной задачей, ретрай только целиком
    # переменные для dbt передаём явно: задача Airflow 3 не обязана наследовать окружение родителя
    BashOperator(
        task_id="dbt_build",
        bash_command=(
            f"'{DBT_BIN}' build --project-dir '{PROJECT}' --profiles-dir '{PROJECT}' "
            f"--no-use-colors 2>&1"
        ),
        env={
            "DUCKDB_PATH": DUCKDB_PATH,
            "DBT_SEND_ANONYMOUS_USAGE_STATS": "false",
            "DO_NOT_TRACK": "1",
        },
        append_env=True,
    )
