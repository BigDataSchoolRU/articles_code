# mlflow==2.22.0, scikit-learn==1.5.2. Реальный вывод даёт только прогон selfcheck.sh. Происхождение: проверено прогоном на стенде 2026-12-19.
"""Шаг 3. Потребитель грузит модель по алиасу; после переназначения алиаса тот же код получает другую версию."""
import os

import mlflow
import mlflow.pyfunc
import mlflow.sklearn
from mlflow import MlflowClient
from mlflow.exceptions import MlflowException
from sklearn.datasets import load_iris
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier

TRACKING_URI = os.environ.get("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000")
EXPERIMENT = "model_registry_demo"
MODEL_NAME = "iris_classifier"
ALIAS = "champion"
# Код потребителя знает только эту строку. Номера версии в ней нет.
MODEL_URI = f"models:/{MODEL_NAME}@{ALIAS}"


def register(client: MlflowClient, model, algorithm: str, X, y) -> str:
    """Логирует модель в новый run и возвращает номер созданной версии."""
    with mlflow.start_run(run_name=algorithm) as run:
        mlflow.log_param("algorithm", algorithm)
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


def consume(X_sample) -> None:
    """Код сервиса инференса: загрузка по URI с алиасом и предсказание."""
    model = mlflow.pyfunc.load_model(MODEL_URI)
    # run_id из метаданных загруженной модели показывает, какая версия реально приехала
    print(f"  загружено по {MODEL_URI}, run_id={model.metadata.run_id}")
    print(f"  предсказания: {list(model.predict(X_sample))}")


def main() -> None:
    mlflow.set_tracking_uri(TRACKING_URI)
    mlflow.set_experiment(EXPERIMENT)
    client = MlflowClient()

    X, y = load_iris(return_X_y=True)
    # По одному образцу каждого класса: 0, 1 и 2
    X_sample = X[[0, 50, 100]]

    # Если алиаса ещё нет, регистрируем логистическую регрессию и ставим на неё алиас.
    try:
        current = client.get_model_version_by_alias(MODEL_NAME, ALIAS)
    except MlflowException:
        v = register(client, LogisticRegression(max_iter=200).fit(X, y), "LogisticRegression", X, y)
        client.set_registered_model_alias(MODEL_NAME, ALIAS, v)
        current = client.get_model_version_by_alias(MODEL_NAME, ALIAS)

    print(f"До переключения: @{ALIAS} -> версия {current.version} (run {current.run_id})")
    consume(X_sample)

    # Новая версия: дерево глубины 1 различает только два класса,
    # поэтому её предсказания заметно отличаются от предыдущей.
    challenger = DecisionTreeClassifier(max_depth=1, random_state=42).fit(X, y)
    new_version = register(client, challenger, "DecisionTreeClassifier", X, y)
    print(f"Зарегистрирована версия {new_version}, алиас пока не тронут")

    # Продвижение версии это одна операция в реестре: перевесить алиас.
    client.set_registered_model_alias(MODEL_NAME, ALIAS, new_version)
    promoted = client.get_model_version_by_alias(MODEL_NAME, ALIAS)
    print(f"После переключения: @{ALIAS} -> версия {promoted.version} (run {promoted.run_id})")
    consume(X_sample)

    # Алиас уникален внутри модели: у прежней версии он пропал.
    old = client.get_model_version(MODEL_NAME, current.version)
    print(f"Алиасы версии {old.version}: {list(old.aliases)}")
    print(f"Алиасы версии {promoted.version}: {list(promoted.aliases)}")


if __name__ == "__main__":
    main()
