# mlflow==2.22.0, scikit-learn==1.5.2. Реальный вывод даёт только прогон selfcheck.sh. Происхождение: проверено прогоном на стенде 2026-12-19.
"""Шаг 1. Обучаем модель, логируем её в run и сразу регистрируем как новую версию в реестре."""
import os
import tempfile
import time
from pathlib import Path

import mlflow
import mlflow.sklearn
from mlflow import MlflowClient
from sklearn.datasets import load_iris
from sklearn.linear_model import LogisticRegression

TRACKING_URI = os.environ.get("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000")
EXPERIMENT = "model_registry_demo"
MODEL_NAME = "iris_classifier"


def human_size(n_bytes: int) -> str:
    """Размер в читаемых единицах с шагом 1024."""
    size = float(n_bytes)
    for unit in ("Б", "КБ", "МБ", "ГБ", "ТБ"):
        if size < 1024 or unit == "ТБ":
            return f"{int(size)} {unit}" if unit == "Б" else f"{size:.2f} {unit}"
        size /= 1024
    return f"{size:.2f} ТБ"


def wait_ready(client: MlflowClient, name: str, version: str, timeout: int = 60):
    """Регистрация может пройти через статус PENDING_REGISTRATION, ждём финального статуса."""
    deadline = time.time() + timeout
    while True:
        mv = client.get_model_version(name, version)
        if mv.status != "PENDING_REGISTRATION" or time.time() > deadline:
            return mv
        time.sleep(1)


def main() -> None:
    mlflow.set_tracking_uri(TRACKING_URI)
    mlflow.set_experiment(EXPERIMENT)

    X, y = load_iris(return_X_y=True)
    model = LogisticRegression(max_iter=200).fit(X, y)

    # Run эксперимента: параметры, метрика и сам артефакт модели.
    # registered_model_name заставляет MLflow после логирования создать
    # зарегистрированную модель (если её нет) и новую версию, которая ссылается на этот run.
    with mlflow.start_run(run_name="logreg") as run:
        mlflow.log_param("algorithm", "LogisticRegression")
        mlflow.log_metric("train_accuracy", model.score(X, y))
        mlflow.sklearn.log_model(
            sk_model=model,
            artifact_path="model",
            registered_model_name=MODEL_NAME,
            input_example=X[:2],
        )

    client = MlflowClient()

    # Находим версию, созданную именно из этого run: связь run -> версия и есть lineage.
    created = [
        mv for mv in client.search_model_versions(f"run_id='{run.info.run_id}'")
        if mv.name == MODEL_NAME
    ]
    if not created:
        raise SystemExit("версия не найдена в реестре после log_model")
    mv = wait_ready(client, MODEL_NAME, created[0].version)

    print(f"Зарегистрированная модель: {mv.name}")
    print(f"Новая версия:   {mv.version}")
    print(f"Статус:         {mv.status}")
    print(f"Исходный run:   {mv.run_id}")
    print(f"Source:         {mv.source}")

    # Все версии модели в реестре: при повторных запусках номер растёт на 1.
    all_versions = sorted(
        client.search_model_versions(f"name='{MODEL_NAME}'"), key=lambda v: int(v.version)
    )
    print("Версии в реестре:", ", ".join(v.version for v in all_versions))

    # Что физически хранится за версией: скачиваем артефакты по URI models:/<имя>/<версия>.
    uri = f"models:/{MODEL_NAME}/{mv.version}"
    with tempfile.TemporaryDirectory() as tmp:
        local = Path(mlflow.artifacts.download_artifacts(artifact_uri=uri, dst_path=tmp))
        files = sorted(p for p in local.rglob("*") if p.is_file())
        total = 0
        print(f"Артефакты по {uri}:")
        for p in files:
            size = p.stat().st_size
            total += size
            print(f"  {p.relative_to(local)}  {human_size(size)}")
        print(f"Итого: {human_size(total)} ({total} байт) в {len(files)} файлах")


if __name__ == "__main__":
    main()
