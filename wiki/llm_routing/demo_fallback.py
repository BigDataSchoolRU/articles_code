# Пин: python3, только стандартная библиотека; LiteLLM proxy по compose.yaml. Происхождение: параметр mock_testing_fallbacks описан в документации LiteLLM (proxy/reliability); набор выводимых заголовков зависит от версии, печатаются все x-litellm-*.
import json
import urllib.request

URL = "http://127.0.0.1:4000/v1/chat/completions"


def call(model, extra=None):
    body = {"model": model, "messages": [{"role": "user", "content": "Привет"}]}
    if extra:
        body.update(extra)
    req = urllib.request.Request(
        URL, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        headers = {k.lower(): v for k, v in r.headers.items()}
        return json.loads(r.read()), headers


def show(title, model, extra=None):
    data, headers = call(model, extra)
    print(f"--- {title}")
    print("запрошен алиас:", model)
    print("model в ответе:", data.get("model"))
    print("текст:", data["choices"][0]["message"]["content"])
    for k, v in sorted(headers.items()):
        if k.startswith("x-litellm"):
            print(f"заголовок {k}: {v}")


# 1. Штатный вызов: отвечает strong
show("без отказа", "strong")

# 2. Принудительный отказ первой модели: роутер должен уйти на cheap по fallbacks
show("отказ strong, fallback", "strong", {"mock_testing_fallbacks": True})
