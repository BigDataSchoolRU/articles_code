# openai==1.55.3 (Python SDK), LiteLLM Proxy main-v1.72.6-stable. Происхождение: написано по документации, НЕ прогонялось; реальный вывод даст первый прогон selfcheck.sh.
"""Запрос через шлюз обычным OpenAI-клиентом.

Механизм: код приложения остаётся тем же, что и при работе с провайдером
напрямую. Меняются только base_url (адрес шлюза) и ключ (ключ шлюза, а не
провайдера). Имя модели это алиас из конфига шлюза.
"""
import os
import sys
from collections import Counter

import openai
from openai import OpenAI

GATEWAY_URL = os.environ.get("GATEWAY_URL", "http://127.0.0.1:4000")
GATEWAY_KEY = os.environ.get("LITELLM_MASTER_KEY")


def main() -> int:
    if not GATEWAY_KEY:
        print("не задана переменная окружения LITELLM_MASTER_KEY")
        return 2

    print(f"openai SDK {openai.__version__}, шлюз {GATEWAY_URL}")

    # Единственное отличие от прямого вызова провайдера: base_url и ключ шлюза
    client = OpenAI(base_url=GATEWAY_URL, api_key=GATEWAY_KEY, timeout=30, max_retries=0)

    # 1. Какие имена моделей шлюз показывает приложению
    aliases = sorted({m.id for m in client.models.list().data})
    print("алиасы, видимые приложению:", ", ".join(aliases))

    # 2. Шесть одинаковых запросов на алиас chat.
    #    За алиасом две модели, по тексту ответа видно, какая ответила.
    answered = Counter()
    for i in range(1, 7):
        resp = client.chat.completions.create(
            model="chat",
            messages=[{"role": "user", "content": "Что такое AI Gateway?"}],
        )
        text = resp.choices[0].message.content or ""
        marker = text.split(":", 1)[0]
        answered[marker] += 1
        print(f"запрос {i}: model={resp.model!r} ответ={text!r}")
    print("распределение по моделям пула:", dict(answered))

    # 3. Аутентификация на шлюзе: чужой ключ не проходит.
    #    Неверный ключ получаем переворотом настоящего, литерала в коде нет.
    bad_client = OpenAI(base_url=GATEWAY_URL, api_key=GATEWAY_KEY[::-1], timeout=30, max_retries=0)
    rejected = False
    try:
        bad_client.chat.completions.create(
            model="chat",
            messages=[{"role": "user", "content": "ping"}],
        )
        print("неверный ключ: запрос ПРОШЁЛ, шлюз ключ не проверил")
    except openai.APIStatusError as e:
        rejected = True
        print(f"неверный ключ: шлюз отклонил запрос, HTTP {e.status_code}")

    # Проверки: все ответы пришли из пула chat, неверный ключ отклонён
    ok = sum(answered.values()) == 6 and set(answered) <= {"chat/A", "chat/B"} and rejected
    print("итог:", "OK" if ok else "НЕ ОК")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
