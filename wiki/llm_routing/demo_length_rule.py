# Пин: python3, только стандартная библиотека; LiteLLM proxy по compose.yaml. Происхождение: собственный пример правила маршрутизации по длине промпта, не из документации; роутер LiteLLM здесь только исполняет выбранный алиас.
import json
import urllib.request

URL = "http://127.0.0.1:4000/v1/chat/completions"
THRESHOLD = 200  # символов; порог условный


def pick_model(prompt):
    # Правило: длинный промпт считаем сложным и отправляем на strong
    return "strong" if len(prompt) > THRESHOLD else "cheap"


def ask(prompt):
    model = pick_model(prompt)
    body = {"model": model, "messages": [{"role": "user", "content": prompt}]}
    req = urllib.request.Request(
        URL, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.loads(r.read())
    print(f"длина={len(prompt)} -> алиас={model}, model в ответе={data.get('model')}, текст={data['choices'][0]['message']['content']}")


ask("Сколько будет 2+2?")
ask("Разбери архитектуру системы подробно. " * 10)
