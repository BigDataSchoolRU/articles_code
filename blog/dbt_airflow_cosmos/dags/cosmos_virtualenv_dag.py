# DbtDag, ExecutionMode.VIRTUALENV, граф через dbt ls из основного окружения. astronomer-cosmos 1.16.1, Airflow 3.4.1. Написан для статьи.
import os
from datetime import datetime
from pathlib import Path

from cosmos import DbtDag, ExecutionConfig, ProfileConfig, ProjectConfig, RenderConfig
from cosmos.constants import ExecutionMode, LoadMode

PROJECT = Path(os.environ["DBT_PROJECT_DIR"])

# конфигурация внутри файла: DAG не зависит от соседнего модуля при импорте
profile_config = ProfileConfig(
    profile_name="jaffle",
    target_name="dev",
    profiles_yml_filepath=PROJECT / "profiles.yml",
)

# VIRTUALENV: исполнение в отдельном venv, который создаёт Cosmos; граф при парсинге строит dbt ls основного окружения
cosmos_virtualenv_dag = DbtDag(
    dag_id="cosmos_virtualenv_dag",
    project_config=ProjectConfig(dbt_project_path=PROJECT),
    profile_config=profile_config,
    render_config=RenderConfig(
        load_method=LoadMode.DBT_LS,
        dbt_executable_path=os.environ["DBT_BIN"],
    ),
    execution_config=ExecutionConfig(
        execution_mode=ExecutionMode.VIRTUALENV,
        virtualenv_dir=Path(os.environ["COSMOS_VENV_DIR"]),
    ),
    operator_args={
        "install_deps": False,
        "py_requirements": [
            f"dbt-core=={os.environ['DBT_CORE_PIN']}",
            f"dbt-duckdb=={os.environ['DBT_DUCKDB_PIN']}",
        ],
        "py_system_site_packages": False,
    },
    schedule=None,
    start_date=datetime(2026, 1, 1),
    catchup=False,
)
