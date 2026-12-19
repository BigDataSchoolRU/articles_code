# DbtDag, ExecutionMode.LOCAL. astronomer-cosmos 1.16.1, Airflow 3.4.1. Написан для статьи, не копия примера из репозитория Cosmos.
import os
from datetime import datetime
from pathlib import Path

from cosmos import DbtDag, ExecutionConfig, ProfileConfig, ProjectConfig
from cosmos.constants import ExecutionMode

PROJECT = Path(os.environ["DBT_PROJECT_DIR"])

# профиль берём из profiles.yml проекта, без Airflow connection
profile_config = ProfileConfig(
    profile_name="jaffle",
    target_name="dev",
    profiles_yml_filepath=PROJECT / "profiles.yml",
)

# LOCAL: dbt запускается подпроцессом в окружении воркера Airflow
cosmos_local_dag = DbtDag(
    dag_id="cosmos_local_dag",
    project_config=ProjectConfig(dbt_project_path=PROJECT),
    profile_config=profile_config,
    execution_config=ExecutionConfig(
        execution_mode=ExecutionMode.LOCAL,
        dbt_executable_path=os.environ["DBT_BIN"],
    ),
    operator_args={"install_deps": False},
    schedule=None,
    start_date=datetime(2026, 1, 1),
    catchup=False,
)
