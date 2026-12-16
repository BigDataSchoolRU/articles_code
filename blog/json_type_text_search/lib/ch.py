# ClickHouse 26.8.62.8 по HTTP, requests 2.32.5. Помощник демо, написан по брифу, до прогона не проверялся.
import os
import re
import time
import uuid

import requests

BASE = os.environ.get("CH_URL", "http://127.0.0.1:8123")


class ChError(Exception):
    pass


def clean(text):
    # убираем пути и PID из текста ошибки, остальной текст не режем
    text = re.sub(r"/(?:home|root|usr)/\S*", "<path>", text)
    text = re.sub(r"\bPID\s*:?\s*\d+", "PID <n>", text)
    return text.strip()


def q(sql, settings=None, data=None):
    """Выполнить запрос. Если есть data, SQL уходит в параметр query, тело это данные."""
    params = dict(settings or {})
    if data is None:
        r = requests.post(BASE, params=params, data=sql.encode("utf-8"), timeout=600)
    else:
        params["query"] = sql
        r = requests.post(BASE, params=params, data=data, timeout=600)
    if r.status_code != 200:
        raise ChError(clean(r.text))
    return r.text


def wait_ready(timeout=180):
    """Ждём, пока сервер начнёт отвечать на SELECT."""
    end = time.time() + timeout
    last = "нет ответа"
    while time.time() < end:
        try:
            if q("SELECT 1").strip() == "1":
                return
        except Exception as e:  # noqa: BLE001
            last = clean(str(e))
        time.sleep(2)
    raise SystemExit(f"ClickHouse не готов за {timeout} с: {last}")


def show(title, sql, settings=None):
    """Печатает SQL и полный вывод."""
    print(f"--- {title}")
    print(sql.strip())
    out = q(sql, settings).rstrip()
    print(out if out else "(пустой вывод)")
    return out


def measured(sql, settings=None):
    """Запуск с замером: wall-время и read_rows/read_bytes из system.query_log."""
    qid = str(uuid.uuid4())
    s = dict(settings or {})
    s["query_id"] = qid
    t0 = time.perf_counter()
    res = q(sql, s).strip()
    wall = (time.perf_counter() - t0) * 1000
    q("SYSTEM FLUSH LOGS")
    row = q(
        "SELECT read_rows, formatReadableSize(read_bytes), query_duration_ms "
        f"FROM system.query_log WHERE query_id = '{qid}' AND type = 'QueryFinish' "
        "ORDER BY event_time_microseconds DESC LIMIT 1"
    ).strip().split("\t")
    return res, {"wall_ms": wall, "read_rows": row[0], "read_size": row[1], "log_ms": row[2]}
