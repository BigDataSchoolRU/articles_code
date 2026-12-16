# openai==1.55.3 (Python SDK), LiteLLM Proxy main-v1.72.6-stable. Происхождение: написано по документации, НЕ прогонялось; состав заголовков x-litellm-* и поля usage покажет первый прогон selfcheck.sh.
"""Отказ основной модели, переключение на резервную и учёт токенов.

Механизм: алиас chat-unstable ведёт на бэкенд, который не отвечает.
В конфиге шлюза есть правило fallback chat-unstable -> chat, поэтому
приложение получает обычный ответ и об отказе не узнаёт. Контрольный
алиас chat-no-fallback ведёт на тот же мёртвый бэкенд без правила.
"""
import os
import sys
import time

import openai
from openai import OpenAI

GATEWAY_URL = os.environ.get("GATEWAY_URL", "http://127.0.0.1:4000")
GATEWAY_KEY = os.environ.get("LITELLM_MASTER_KEY")
MESSAGES = [{"role": "user", "content": "Объясни одним предложением, зачем нужен fallback."}]


def main() -> int:
    if not GATEWAY_KEY:
        print("не задана переменная окружения LITELLM_MASTER_KEY")
        return 2

    client = OpenAI(base_url=GATEWAY_URL, api_key=GATEWAY_KEY, timeout=30, max_retries=0)
    print(f"openai SDK {openai.__version__}, шлюз {GATEWAY_URL}")

    # 1. Запрос на алиас с мёртвым бэкендом и правилом fallback.
    #    with_raw_response даёт доступ к HTTP-заголовкам ответа шлюза.
    print("--- chat-unstable: бэкенд не отвечает, правило fallback есть")
    fallback_ok = False
    started = time.monotonic()
    try:
        raw = client.chat.completions.with_raw_response.create(model="chat-unstable", messages=MESSAGES)
        elapsed = time.monotonic() - started
        resp = raw.parse()
        text = resp.choices[0].message.content or ""
        print(f"HTTP {raw.status_code} за {elapsed:.2f} с")
        print(f"запрошен алиас 'chat-unstable', в ответе model={resp.model!r}")
        print(f"ответ: {text!r}")

        # Служебные заголовки шлюза печатаем как есть, без предположений о составе
        gw_headers = {k: v for k, v in raw.headers.items() if k.lower().startswith("x-litellm")}
        if gw_headers:
            print("заголовки шлюза:")
            for name in sorted(gw_headers):
                print(f"  {name}: {gw_headers[name]}")
        else:
            print("заголовков x-litellm-* в ответе нет")

        # Учёт токенов: шлюз возвращает usage в теле ответа
        if resp.usage is not None:
            print(
                "usage: "
                f"prompt_tokens={resp.usage.prompt_tokens} "
                f"completion_tokens={resp.usage.completion_tokens} "
                f"total_tokens={resp.usage.total_tokens}"
            )
        else:
            print("usage: поле в ответе отсутствует")

        # Ответил резервный пул chat: текст начинается с маркера chat/A или chat/B
        fallback_ok = text.startswith(("chat/A", "chat/B"))
        print("переключение на резервную модель:", "да" if fallback_ok else "не подтверждено")
    except openai.APIError as e:
        elapsed = time.monotonic() - started
        print(f"ошибка за {elapsed:.2f} с, fallback не сработал: {type(e).__name__}: {str(e)[:300]}")

    # 2. Контроль: тот же отказ без правила fallback доходит до приложения ошибкой
    print("--- chat-no-fallback: тот же бэкенд, правила fallback нет")
    control_ok = False
    started = time.monotonic()
    try:
        resp = client.chat.completions.create(model="chat-no-fallback", messages=MESSAGES)
        elapsed = time.monotonic() - started
        print(f"неожиданно получен ответ за {elapsed:.2f} с: {resp.choices[0].message.content!r}")
    except openai.APIStatusError as e:
        elapsed = time.monotonic() - started
        control_ok = True
        print(f"приложение получило ошибку за {elapsed:.2f} с: HTTP {e.status_code} {type(e).__name__}")
        print(f"текст ошибки (начало): {str(e)[:300]}")
    except openai.APIError as e:
        elapsed = time.monotonic() - started
        control_ok = True
        print(f"приложение получило ошибку за {elapsed:.2f} с: {type(e).__name__}: {str(e)[:300]}")

    ok = fallback_ok and control_ok
    print("итог:", "OK" if ok else "НЕ ОК")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
