# Помощник для демо: HTTP-клиент ClickHouse на requests==2.32.3. Написан для статьи, не из документации вендора.
import os
import re
import time
import uuid

import requests

URL = os.environ.get("CH_URL", "http://127.0.0.1:8123")
TABLE = "bench_rows"


class CHError(Exception):
    pass


def clean(text):
    # Убираем пути и PID из текста ошибки, остальной текст не режем
    text = re.sub(r"/(home|root|usr)/\S*", "", text)
    text = re.sub(r"\bPID[: =]*\d+", "", text)
    return text.strip()


def run(sql, settings=None, query_id=None):
    params = dict(settings or {})
    if query_id:
        params["query_id"] = query_id
    r = requests.post(URL, params=params, data=sql.encode(), timeout=900)
    if r.status_code != 200:
        raise CHError(clean(r.text)[:3000])
    return r.text


def rows(sql, settings=None, query_id=None):
    out = run(sql.rstrip().rstrip(";") + " FORMAT TabSeparated", settings, query_id)
    return [line.split("\t") for line in out.splitlines()]


def wait_ready(timeout=180):
    # Ждём ответа /ping и рабочего SELECT
    end = time.time() + timeout
    last = "нет ответа"
    while time.time() < end:
        try:
            if requests.get(URL + "/ping", timeout=3).status_code == 200:
                run("SELECT 1")
                return
        except Exception as e:  # noqa: BLE001
            last = clean(str(e))[:300]
        time.sleep(2)
    raise CHError(f"ClickHouse не готов за {timeout} с: {last}")


def fmt_bytes(n):
    n = float(n)
    for unit in ("Б", "КБ", "МБ", "ГБ"):
        if n < 1024 or unit == "ГБ":
            return f"{n:.2f} {unit}" if unit != "Б" else f"{int(n)} Б"
        n /= 1024


SHUFFLE_CANDIDATES = [
    "SELECT id, user_id, amount, payload FROM {t} SHUFFLE LIMIT {n}",
    "SELECT id, user_id, amount, payload FROM {t} ORDER BY SHUFFLE LIMIT {n}",
    "SELECT id, user_id, amount, payload FROM {t} LIMIT {n} SHUFFLE",
]


def shuffle_probe(table=TABLE):
    """Пробует кандидаты синтаксиса SHUFFLE. Возвращает (шаблон или None, журнал).

    «Принят» значит только одно: парсер не вернул ошибку. Перемешивает ли запрос строки,
    проверяет shuffle_check.
    """
    log = []
    for tpl in SHUFFLE_CANDIDATES:
        sql = tpl.format(t=table, n=5)
        try:
            run(sql + " FORMAT Null")
            log.append((tpl, True, ""))
            return tpl, log
        except CHError as e:
            log.append((tpl, False, str(e)[:400]))
    return None, log


def shuffle_check(tpl, table=TABLE, n=1000):
    """Проверяет наблюдением, что делает принятый запрос со словом SHUFFLE.

    Возвращает словарь: как сервер переписал запрос (EXPLAIN SYNTAX), совпали ли два запуска,
    границы id в ответе и работает ли SHUFFLE как имя таблицы в списке колонок.
    """
    sql = tpl.format(t=table, n=n)
    # TSVRaw: переводы строк в тексте запроса печатаются как есть, без экранирования
    syntax = run("EXPLAIN SYNTAX " + sql + " FORMAT TSVRaw").strip()
    first = [r[0] for r in rows(f"SELECT id FROM ({sql})")]
    second = [r[0] for r in rows(f"SELECT id FROM ({sql})")]
    ids = sorted(int(x) for x in first)
    try:
        run(f"SELECT SHUFFLE.id FROM {table} SHUFFLE LIMIT 1 FORMAT Null")
        as_alias = True
    except CHError:
        as_alias = False
    return {
        "syntax": syntax,
        "same": first == second,
        "min": ids[0],
        "max": ids[-1],
        "rows": len(ids),
        "as_alias": as_alias,
    }


def random_keys_sql(cols, table=TABLE, n=1000, total=20_000_000):
    # Случайные значения ключа: читаются только гранулы с этими id. Годится для плотного
    # целочисленного ключа без пропусков, иначе часть значений не найдёт строку.
    spare = n + n // 5
    return (
        f"SELECT {cols} FROM {table} WHERE id IN "
        f"(SELECT DISTINCT rand64() % {total} FROM numbers({spare}) LIMIT {n})"
    )


def new_id(label):
    return f"{label}-{uuid.uuid4().hex[:12]}"


def log_metrics(query_id):
    run("SYSTEM FLUSH LOGS")
    r = rows(
        "SELECT query_duration_ms, memory_usage, read_rows, read_bytes FROM system.query_log "
        f"WHERE query_id = '{query_id}' AND type = 'QueryFinish' LIMIT 1"
    )
    if not r:
        raise CHError(f"в system.query_log нет QueryFinish для {query_id}")
    d, m, rr, rb = r[0]
    return {"ms": int(d), "mem": int(m), "read_rows": int(rr), "read_bytes": int(rb)}
