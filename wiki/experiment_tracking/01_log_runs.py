# MLflow 3.1.0, scikit-learn 1.5.2 · код написан по документации MLflow Tracking (mlflow.org/docs/latest/ml/tracking/), вывод в статью берётся только из прогона стенда
"""Три прогона обучения с разными гиперпараметрами.

Каждый прогон (run) пишет в tracking-сервер:
  * параметры (params) - один раз, неизменяемые;
  * метрики (metrics) - по шагам, с номером эпохи;
  * теги (tags) - свободные пометки;
  * артефакты - файл с коэффициентами и саму модель.
"""
import os

import mlflow
import mlflow.sklearn
import numpy as np
from sklearn.datasets import load_diabetes
from sklearn.linear_model import SGDRegressor
from sklearn.metrics import mean_squared_error
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

TRACKING_URI = os.environ.get("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000")
EXPERIMENT = "wiki-experiment-tracking"
EPOCHS = 20
SEED = 42

# Сетка гиперпараметров: три прогона одного эксперимента
CONFIGS = [
    {"alpha": 1e-4, "eta0": 0.01},
    {"alpha": 1e-2, "eta0": 0.01},
    {"alpha": 1e-4, "eta0": 0.001},
]


def rmse(y_true, y_pred):
    return float(np.sqrt(mean_squared_error(y_true, y_pred)))


def main():
    # Клиент не пишет ни в базу, ни на диск: всё уходит HTTP-запросами на сервер
    mlflow.set_tracking_uri(TRACKING_URI)
    # Эксперимент создаётся при первом обращении, дальше переиспользуется по имени
    mlflow.set_experiment(EXPERIMENT)

    X, y = load_diabetes(return_X_y=True)
    X_train, X_val, y_train, y_val = train_test_split(X, y, test_size=0.25, random_state=SEED)
    scaler = StandardScaler().fit(X_train)
    Xt, Xv = scaler.transform(X_train), scaler.transform(X_val)

    for cfg in CONFIGS:
        run_name = f"sgd_a{cfg['alpha']}_eta{cfg['eta0']}"
        with mlflow.start_run(run_name=run_name) as run:
            # Параметры фиксируют, ЧЕМ этот прогон отличается от соседних
            mlflow.log_params({**cfg, "epochs": EPOCHS, "seed": SEED, "model": "SGDRegressor"})
            mlflow.set_tag("dataset", "sklearn.load_diabetes")

            model = SGDRegressor(
                alpha=cfg["alpha"], eta0=cfg["eta0"],
                learning_rate="constant", random_state=SEED,
            )
            for epoch in range(EPOCHS):
                model.partial_fit(Xt, y_train)
                # Метрика с step: на сервере это ряд значений, а не одно число
                mlflow.log_metrics(
                    {"train_rmse": rmse(y_train, model.predict(Xt)),
                     "val_rmse": rmse(y_val, model.predict(Xv))},
                    step=epoch,
                )

            # Небольшой артефакт-файл: попадёт в хранилище артефактов, а не в БД
            mlflow.log_dict(
                {"coef": model.coef_.round(4).tolist(), "intercept": float(model.intercept_[0])},
                "coefficients.json",
            )
            # Модель целиком (scaler + регрессор), чтобы её можно было загрузить по ссылке на прогон
            pipe = Pipeline([("scaler", scaler), ("sgd", model)])
            mlflow.sklearn.log_model(pipe, name="model")

            final = rmse(y_val, model.predict(Xv))
            print(f"run_id={run.info.run_id} name={run_name} val_rmse={final:.2f}")


if __name__ == "__main__":
    main()
