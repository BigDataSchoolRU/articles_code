# DbtTaskGroup внутри собственного DAG. astronomer-cosmos 1.16.1, Airflow 3.4.1. Написан для статьи.
import os
from datetime import datetime
from pathlib import Path

from airflow.providers.standard.operators.empty import EmptyOperator
from airflow.sdk import DAG
from cosmos import DbtTaskGroup, ExecutionConfig, ProfileConfig, ProjectConfig

PROJECT = Path(os.environ["DBT_PROJECT_DIR"])

profile_config = ProfileConfig(
    profile_name="jaffle",
    target_name="dev",
    profiles_yml_filepath=PROJECT / "profiles.yml",
)

with DAG(
    dag_id="cosmos_taskgroup_dag",
    schedule=None,
    start_date=datetime(2026, 1, 1),
    catchup=False,
) as dag:
    # здесь могла бы быть загрузка данных до dbt
    start = EmptyOperator(task_id="load_raw")
    jaffle = DbtTaskGroup(
        group_id="jaffle",
        project_config=ProjectConfig(dbt_project_path=PROJECT),
        profile_config=profile_config,
        execution_config=ExecutionConfig(dbt_executable_path=os.environ["DBT_BIN"]),
        operator_args={"install_deps": False},
    )
    end = EmptyOperator(task_id="publish")
    start >> jaffle >> end
