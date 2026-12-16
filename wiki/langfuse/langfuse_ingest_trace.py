# Пин: Langfuse 3.63.0 (self-hosted, compose.yaml рядом), Python 3.9+, только стандартная библиотека. Происхождение: вызовы публичного API (/api/public/health, /api/public/ingestion, /api/public/traces/{id}) и формат событий записаны по памяти, с документацией не сверены, прогон не выполнялся. Проверяет первый прогон.
"""Путь одной записи о вызове модели через Langfuse.

Скрипт не обращается к настоящей LLM: вход, выход и счётчики токенов синтетические.
Цель показать механизм: приложение отправляет пакет событий в API, API отвечает сразу,
а трейс становится доступен на чтение позже, когда worker обработает очередь.
"""
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone

HOST = os.environ.get("LANGFUSE_HOST", "http://127.0.0.1:3000").rstrip("/")
WAIT_SEC = int(os.environ.get("LANGFUSE_WAIT_SEC", "300"))


def fmt_size(n):
    """Размер в читаемых единицах с шагом 1024."""
    if n < 1024:
        return f"{n} Б"
    if n < 1024 ** 2:
        return f"{n / 1024:.1f} КБ"
    return f"{n / 1024 ** 2:.1f} МБ"


def iso(dt):
    """Время в ISO 8601 UTC с миллисекундами и суффиксом Z."""
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{dt.microsecond // 1000:03d}Z"


def call(method, path, auth=None, body=None):
    """HTTP-запрос к API. Возвращает (код, разобранный JSON или текст)."""
    headers = {}
    data = None
    if auth:
        headers["Authorization"] = "Basic " + auth
    if body is not None:
        data = body
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(HOST + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            code, raw = resp.status, resp.read()
    except urllib.error.HTTPError as e:
        code, raw = e.code, e.read()
    try:
        return code, json.loads(raw)
    except ValueError:
        return code, raw.decode("utf-8", "replace")


def main():
    public_key = os.environ.get("LANGFUSE_PUBLIC_KEY")
    secret_key = os.environ.get("LANGFUSE_SECRET_KEY")
    if not public_key or not secret_key:
        print("Не заданы LANGFUSE_PUBLIC_KEY и LANGFUSE_SECRET_KEY")
        return 2
    # API-ключи проекта передаются как Basic auth: public key логин, secret key пароль
    auth = base64.b64encode(f"{public_key}:{secret_key}".encode()).decode()

    # Шаг 1. Ждём готовности web: при первом старте он накатывает миграции
    print(f"[1] Ждём {HOST}/api/public/health (до {WAIT_SEC} с)")
    t0 = time.monotonic()
    while True:
        try:
            code, health = call("GET", "/api/public/health")
        except OSError:
            code, health = 0, None
        if code == 200:
            break
        if time.monotonic() - t0 > WAIT_SEC:
            print(f"    web не ответил 200 за {WAIT_SEC} с, последний код {code}")
            return 1
        time.sleep(3)
    print(f"    готов через {time.monotonic() - t0:.1f} с, ответ: {health}")

    # Шаг 2. Собираем пакет: трейс (один запрос пользователя) и generation (один вызов модели)
    trace_id = uuid.uuid4().hex
    generation_id = uuid.uuid4().hex
    end = datetime.now(timezone.utc)
    start = end - timedelta(milliseconds=850)
    question = "Что такое Langfuse?"
    answer = "Платформа наблюдаемости для LLM-приложений."
    batch = {
        "batch": [
            {
                "id": str(uuid.uuid4()),  # id события, по нему API дедуплицирует повторы
                "type": "trace-create",
                "timestamp": iso(start),
                "body": {
                    "id": trace_id,
                    "timestamp": iso(start),
                    "name": "wiki-demo-trace",
                    "userId": "demo-user",
                    "tags": ["wiki", "demo"],
                    "input": {"question": question},
                    "output": {"answer": answer},
                },
            },
            {
                "id": str(uuid.uuid4()),
                "type": "generation-create",
                "timestamp": iso(end),
                "body": {
                    "id": generation_id,
                    "traceId": trace_id,  # связь наблюдения с трейсом
                    "name": "llm-call",
                    "startTime": iso(start),
                    "endTime": iso(end),
                    "model": "demo-model",
                    "modelParameters": {"temperature": 0.2},
                    "input": [{"role": "user", "content": question}],
                    "output": {"role": "assistant", "content": answer},
                    "usage": {"input": 12, "output": 20, "total": 32, "unit": "TOKENS"},
                },
            },
        ]
    }
    payload = json.dumps(batch, ensure_ascii=False).encode("utf-8")
    print(f"[2] Пакет: {len(batch['batch'])} события, размер {fmt_size(len(payload))}, trace_id {trace_id}")

    # Шаг 3. Отправка. API подтверждает приём, обработка идёт асинхронно
    t_send = time.monotonic()
    code, resp = call("POST", "/api/public/ingestion", auth=auth, body=payload)
    print(f"[3] POST /api/public/ingestion -> HTTP {code} за {(time.monotonic() - t_send) * 1000:.0f} мс")
    if not isinstance(resp, dict):
        print(f"    неожиданный ответ: {resp}")
        return 1
    successes, errors = resp.get("successes", []), resp.get("errors", [])
    print(f"    принято событий: {len(successes)}, ошибок: {len(errors)}")
    if code not in (200, 201, 207) or errors:
        print(f"    ответ: {resp}")
        return 1

    # Шаг 4. Читаем трейс обратно. Пока worker не записал его в хранилище, API отвечает 404
    print("[4] GET /api/public/traces/{id}: опрашиваем, пока трейс не появится")
    attempts = 0
    trace = None
    while time.monotonic() - t_send < 90:
        attempts += 1
        code, trace = call("GET", f"/api/public/traces/{trace_id}", auth=auth)
        if code == 200 and isinstance(trace, dict):
            break
        if code != 404:
            print(f"    попытка {attempts}: HTTP {code}")
        trace = None
        time.sleep(0.5)
    if trace is None:
        print(f"    трейс не появился за 90 с, попыток {attempts}, последний код {code}")
        return 1
    print(f"    трейс доступен через {time.monotonic() - t_send:.1f} с после отправки, попыток {attempts}")

    # Шаг 5. Что вернулось из хранилища
    observations = trace.get("observations") or []
    print("[5] Прочитано:")
    print(f"    name: {trace.get('name')}, userId: {trace.get('userId')}, tags: {trace.get('tags')}")
    print(f"    input: {json.dumps(trace.get('input'), ensure_ascii=False)}")
    print(f"    output: {json.dumps(trace.get('output'), ensure_ascii=False)}")
    print(f"    наблюдений в трейсе: {len(observations)}")
    for obs in observations:
        if not isinstance(obs, dict):
            print(f"    наблюдение: {obs}")
            continue
        usage = obs.get("usageDetails") or obs.get("usage")
        print(
            f"    {obs.get('type')} {obs.get('name')}: model={obs.get('model')}, "
            f"usage={json.dumps(usage, ensure_ascii=False)}, latency={obs.get('latency')}"
        )
    print(f"    размер ответа API: {fmt_size(len(json.dumps(trace, ensure_ascii=False).encode('utf-8')))}")
    if not observations:
        # Трейс и наблюдение пишутся разными заданиями, наблюдение может отстать
        print("    наблюдение ещё не обработано, повторите чтение позже")
    print(f"UI: {HOST}/project/wiki-project/traces/{trace_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
