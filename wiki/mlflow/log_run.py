# MLflow 3.1.0 (образ ghcr.io/mlflow/mlflow:v3.1.0). Происхождение: написано по памяти об API MLflow 3.x, на стенде не прогонялось и с документацией не сверялось; вывод появится только после прогона.
"""Запись одного запуска эксперимента: параметры, метрика по шагам, текстовый артефакт и модель.

Обучения здесь нет: значения loss заданы константами, чтобы показать механизм записи,
а не качество модели.
"""
import os

import mlflow
from mlflow.pyfunc import PythonModel

TRACKING_URI = os.environ.get("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000")
EXPERIMENT = "wiki_mlflow_demo"


class ThresholdModel(PythonModel):
    """Минимальная модель без внешних библиотек: сравнивает число с порогом."""

    def __init__(self, threshold):
        self.threshold = threshold

    def predict(self, context, model_input, params=None):
        return [int(float(x) > self.threshold) for x in model_input]


def main():
    # Клиент не пишет в хранилище напрямую: все вызовы ниже уходят на сервер по REST.
    mlflow.set_tracking_uri(TRACKING_URI)
    experiment = mlflow.set_experiment(EXPERIMENT)

    print("mlflow (клиент):", mlflow.__version__)
    print("tracking uri:", TRACKING_URI)
    print("experiment_id:", experiment.experiment_id)
    print("artifact_location эксперимента:", experiment.artifact_location)

    with mlflow.start_run(run_name="threshold_baseline") as run:
        # Параметры: пары ключ-значение, пишутся один раз на запуск.
        mlflow.log_params({"threshold": 0.5, "epochs": 3})

        # Метрика: одно имя, несколько точек по шагам. Сервер хранит всю историю.
        for step, loss in enumerate([0.9, 0.6, 0.4]):
            mlflow.log_metric("loss", loss, step=step)

        # Обычный файл-артефакт запуска: уходит на сервер по HTTP, а не в базу метаданных.
        mlflow.log_text("порог 0.5, обучения не было\n", "notes/readme.txt")

        # Модель: MLflow упаковывает объект в каталог с MLmodel, pickle и файлами зависимостей.
        # pip_requirements задан явно, чтобы не запускать автоопределение зависимостей.
        model_info = mlflow.pyfunc.log_model(
            name="model",
            python_model=ThresholdModel(0.5),
            pip_requirements=[f"mlflow=={mlflow.__version__}"],
        )

        print("run_id:", run.info.run_id)
        print("artifact_uri запуска:", run.info.artifact_uri)
        print("model_uri:", model_info.model_uri)
        # В MLflow 3.x у модели свой идентификатор; печатаем, если поле есть.
        print("model_id:", getattr(model_info, "model_id", None))

    # Регистрация в Model Registry сюда не включена: она не подтверждена прогоном на этой версии.
    print("запуск записан")


if __name__ == "__main__":
    main()
