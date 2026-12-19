# mlflow==2.22.0, scikit-learn==1.5.2. Реальный вывод даёт только прогон selfcheck.sh. Происхождение: проверено прогоном на стенде 2026-12-19.
"""Шаг 2. Назначаем версии алиас и тег и читаем её метаданные вместе со ссылкой на исходный run."""
import os

import mlflow
import mlflow.sklearn
from mlflow import MlflowClient
from sklearn.datasets import load_iris
from sklearn.linear_model import LogisticRegression

TRACKING_URI = os.environ.get("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000")
EXPERIMENT = "model_registry_demo"
MODEL_NAME = "iris_classifier"
ALIAS = "champion"


def latest_version(client: MlflowClient) -> str:
    """Берём самую свежую версию. Если реестр пуст, сами регистрируем первую."""
    versions = client.search_model_versions(f"name='{MODEL_NAME}'")
    if versions:
        return max(versions, key=lambda v: int(v.version)).version

    X, y = load_iris(return_X_y=True)
    model = LogisticRegression(max_iter=200).fit(X, y)
    with mlflow.start_run(run_name="logreg") as run:
        mlflow.log_param("algorithm", "LogisticRegression")
        mlflow.log_metric("train_accuracy", model.score(X, y))
        mlflow.sklearn.log_model(
            sk_model=model, artifact_path="model",
            registered_model_name=MODEL_NAME, input_example=X[:2],
        )
    created = [
        mv for mv in client.search_model_versions(f"run_id='{run.info.run_id}'")
        if mv.name == MODEL_NAME
    ]
    return created[0].version


def main() -> None:
    mlflow.set_tracking_uri(TRACKING_URI)
    mlflow.set_experiment(EXPERIMENT)
    client = MlflowClient()

    version = latest_version(client)

    # Алиас это изменяемый именованный указатель на одну версию модели.
    # Потребитель ссылается на алиас, а не на номер версии.
    client.set_registered_model_alias(MODEL_NAME, ALIAS, version)

    # Тег это произвольная пара ключ-значение на версии, например результат валидации.
    client.set_model_version_tag(MODEL_NAME, version, "validation_status", "approved")

    # Читаем версию через алиас, так её видит потребитель.
    mv = client.get_model_version_by_alias(MODEL_NAME, ALIAS)
    print(f"Алиас @{ALIAS} указывает на версию {mv.version}")
    print(f"Алиасы версии:  {list(mv.aliases)}")
    print(f"Теги версии:    {dict(mv.tags)}")
    print(f"Создана (ms):   {mv.creation_timestamp}")
    print(f"Source:         {mv.source}")

    # Lineage: по run_id из версии поднимаем run и видим, как модель обучали.
    run = client.get_run(mv.run_id)
    print(f"Исходный run:   {mv.run_id}")
    print(f"  эксперимент:  {run.info.experiment_id}")
    print(f"  параметры:    {run.data.params}")
    print(f"  метрики:      {run.data.metrics}")

    # URI, по которому эту версию забирает сервис инференса.
    print(f"URI для потребителя: models:/{MODEL_NAME}@{ALIAS}")


if __name__ == "__main__":
    main()
