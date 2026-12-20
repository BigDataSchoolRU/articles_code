# MLflow 3.1.0 · код написан по документации MLflow Tracking (search_runs, MlflowClient), вывод в статью берётся только из прогона стенда
"""Сравнение прогонов: то, ради чего трекинг вообще ведут.

search_runs возвращает таблицу прогонов эксперимента с колонками params.*, metrics.*, tags.*;
метрики в ней - последнее значение ряда. Полный ряд по шагам отдаёт get_metric_history.
"""
import os

import mlflow
from mlflow.tracking import MlflowClient

TRACKING_URI = os.environ.get("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000")
EXPERIMENT = "wiki-experiment-tracking"


def human_size(n):
    """Размер в читаемых единицах с шагом 1024."""
    if n is None:
        return "-"
    size = float(n)
    for unit in ("Б", "КБ", "МБ", "ГБ"):
        if size < 1024 or unit == "ГБ":
            return f"{size:.0f} {unit}" if unit == "Б" else f"{size:.2f} {unit}"
        size /= 1024


def main():
    mlflow.set_tracking_uri(TRACKING_URI)
    client = MlflowClient()

    # Сортировка на стороне сервера по последнему значению метрики
    runs = mlflow.search_runs(
        experiment_names=[EXPERIMENT],
        order_by=["metrics.val_rmse ASC"],
    )
    if runs.empty:
        raise SystemExit("нет прогонов: сначала запустите 01_log_runs.py")

    cols = ["run_id", "tags.mlflow.runName", "params.alpha", "params.eta0",
            "metrics.train_rmse", "metrics.val_rmse"]
    print("Прогоны, лучший сверху:")
    print(runs[cols].round(2).to_string(index=False))

    best = runs.iloc[0]
    print(f"\nЛучший прогон: {best['tags.mlflow.runName']} ({best['run_id']})")

    # Ряд метрики по шагам: каждая точка - отдельная запись (key, value, step, timestamp)
    history = sorted(client.get_metric_history(best["run_id"], "val_rmse"), key=lambda m: m.step)
    print(f"val_rmse по шагам, всего точек: {len(history)}")
    for m in history[:3] + history[-3:]:
        print(f"  step={m.step:>2} val_rmse={m.value:.2f}")

    # Артефакты прогона: только ссылки и размеры, сами файлы лежат в хранилище артефактов
    print("\nАртефакты прогона:")
    for a in client.list_artifacts(best["run_id"]):
        kind = "каталог" if a.is_dir else human_size(a.file_size)
        print(f"  {a.path:<24} {kind}")
    print(f"artifact_uri: {client.get_run(best['run_id']).info.artifact_uri}")


if __name__ == "__main__":
    main()
