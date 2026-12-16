# MLflow 3.1.0 (образ ghcr.io/mlflow/mlflow:v3.1.0). Происхождение: написано по памяти о REST API MLflow, на стенде не прогонялось и с документацией не сверялось; эндпоинты logged-models отмечены в коде как неподтверждённые.
"""Чтение последнего запуска обратно через REST, без клиента mlflow: только стандартная библиотека.

Показывает, что и где сохранилось: метаданные отдаёт сервер из базы,
файлы лежат в каталоге артефактов.
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE = os.environ.get("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000").rstrip("/")
API = BASE + "/api/2.0/mlflow"
EXPERIMENT = "wiki_mlflow_demo"

# Пути хранилища внутри контейнера сервера (заданы в compose.yaml).
DB_PATH = "/mlflow/mlflow.db"
ARTIFACTS_DIR = "/mlflow/artifacts"


def readable(size):
    """Размер в читаемых единицах с шагом 1024."""
    size = float(size)
    for unit in ("Б", "КБ", "МБ", "ГБ"):
        if size < 1024 or unit == "ГБ":
            return f"{int(size)} {unit}" if unit == "Б" else f"{size:.2f} {unit}"
        size /= 1024


def call(method, path, params=None, body=None):
    url = API + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode() or "{}")


def list_artifacts(run_id, path=""):
    """Рекурсивный обход артефактов запуска через artifacts/list."""
    params = {"run_id": run_id}
    if path:
        params["path"] = path
    found = []
    for item in call("GET", "/artifacts/list", params).get("files", []):
        if item.get("is_dir"):
            found.extend(list_artifacts(run_id, item["path"]))
        else:
            found.append((item["path"], int(item.get("file_size", 0))))
    return found


def show_logged_model(run):
    """Модель как отдельная сущность MLflow 3.x. Эндпоинт взят по памяти, прогоном не подтверждён."""
    outputs = run.get("outputs") or {}
    models = outputs.get("model_outputs") or outputs.get("modelOutputs") or []
    if not models:
        print("outputs запуска: ссылок на модели нет")
        return
    model_id = models[0].get("model_id") or models[0].get("modelId")
    print("outputs запуска, model_id:", model_id)
    try:
        info = call("GET", "/logged-models/" + model_id).get("model", {}).get("info", {})
        print("logged model name:", info.get("name"))
        print("logged model artifact_uri:", info.get("artifact_uri"))
    except urllib.error.HTTPError as err:
        print(f"эндпоинт logged-models не подтверждён: HTTP {err.code}")


def show_storage():
    """Что лежит на диске сервера. Работает, когда скрипт запущен в контейнере сервера."""
    if not os.path.exists(DB_PATH):
        print("хранилище сервера с этой машины не видно, шаг пропущен")
        return
    print(f"база метаданных {DB_PATH}: {readable(os.path.getsize(DB_PATH))}")
    total = 0
    files = []
    for root, _dirs, names in os.walk(ARTIFACTS_DIR):
        for name in names:
            full = os.path.join(root, name)
            size = os.path.getsize(full)
            total += size
            files.append((os.path.relpath(full, ARTIFACTS_DIR), size))
    print(f"каталог артефактов {ARTIFACTS_DIR}: файлов {len(files)}, всего {readable(total)}")
    for rel, size in sorted(files)[:30]:
        print(f"  {rel}  {readable(size)}")


def main():
    # 1. Эксперимент по имени.
    exp = call("GET", "/experiments/get-by-name", {"experiment_name": EXPERIMENT})["experiment"]
    print("experiment_id:", exp["experiment_id"])
    print("artifact_location:", exp.get("artifact_location"))

    # 2. Последний запуск в эксперименте.
    found = call("POST", "/runs/search", body={
        "experiment_ids": [exp["experiment_id"]],
        "max_results": 1,
        "order_by": ["attributes.start_time DESC"],
    })
    runs = found.get("runs", [])
    if not runs:
        print("запусков нет: сначала выполните log_run.py")
        return 1
    run_id = runs[0]["info"]["run_id"]

    # 3. Запуск целиком: статус, параметры, последние значения метрик.
    run = call("GET", "/runs/get", {"run_id": run_id})["run"]
    info, data = run["info"], run.get("data", {})
    print("run_id:", run_id)
    print("run_name:", info.get("run_name"))
    print("status:", info.get("status"))
    print("artifact_uri:", info.get("artifact_uri"))
    print("params:", {p["key"]: p["value"] for p in data.get("params", [])})
    print("metrics (последние значения):", {m["key"]: m["value"] for m in data.get("metrics", [])})

    # 4. История метрики: все точки по шагам, а не только последняя.
    history = call("GET", "/metrics/get-history", {"run_id": run_id, "metric_key": "loss"})
    for point in history.get("metrics", []):
        print(f"  loss step={point.get('step')} value={point.get('value')}")

    # 5. Артефакты запуска и их размеры.
    artifacts = list_artifacts(run_id)
    print("артефактов запуска:", len(artifacts))
    for path, size in artifacts:
        print(f"  {path}  {readable(size)}")

    # 6. Модель и физическое хранилище.
    show_logged_model(run)
    show_storage()
    return 0


if __name__ == "__main__":
    sys.exit(main())
