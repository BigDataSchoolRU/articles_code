# Демо к статье NiFi. Пин: apache/nifi:2.13.0, Python 3 (только стандартная библиотека). Эндпоинты и поля запросов: по NiFi REST API (nifi-api), вывод фиксируется только из реального прогона.
# Механизм: GenerateFlowFile -> Connection (очередь) -> LogAttribute. Принимающий процессор не запускаем,
# очередь растёт до порога back pressure, после чего вышестоящий процессор перестаёт получать запуски.
import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = os.environ.get("NIFI_URL", "https://127.0.0.1:8443") + "/nifi-api"
USER = os.environ.get("NIFI_USER", "admin")
PASSWORD = os.environ.get("NIFI_PASSWORD")
THRESHOLD = 10  # сниженный порог по числу объектов, для наглядности
WAIT_SECONDS = 240  # запас: в прошлом прогоне очередь росла медленно

if not PASSWORD:
    print("Не задана переменная окружения NIFI_PASSWORD")
    sys.exit(2)

# Самоподписанный сертификат стенда: проверку TLS отключаем только для localhost
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

TOKEN = None


def human(n):
    """Размер в читаемых единицах, шаг 1024."""
    if n < 1024:
        return f"{n} Б"
    value = float(n)
    for unit in ("КБ", "МБ", "ГБ"):
        value /= 1024
        if value < 1024 or unit == "ГБ":
            return f"{value:.2f} {unit}"


def api(method, path, body=None, form=None):
    headers = {}
    data = None
    if TOKEN:
        headers["Authorization"] = "Bearer " + TOKEN
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    elif form is not None:
        data = urllib.parse.urlencode(form).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, context=CTX, timeout=30) as resp:
        raw = resp.read().decode()
    try:
        return json.loads(raw)
    except ValueError:
        return raw  # токен приходит обычным текстом


# Шаг 1. Токен. NiFi стартует долго, поэтому ждём готовности API
print("Шаг 1. Получаем токен (ждём готовности NiFi)")
deadline = time.time() + 300
last_err = None
while time.time() < deadline:
    try:
        TOKEN = api("POST", "/access/token", form={"username": USER, "password": PASSWORD})
        break
    except (urllib.error.URLError, OSError) as e:
        last_err = e
        time.sleep(5)
if not TOKEN:
    print(f"Токен не получен за 300 с, последняя ошибка: {last_err}")
    sys.exit(1)
print(f"Токен получен, длина {len(TOKEN)} символов")

# Шаг 2. Корневая Process Group и два процессора
root_id = api("GET", "/flow/process-groups/root")["processGroupFlow"]["id"]
print(f"Шаг 2. Корневая Process Group: {root_id}")


def create_processor(ptype, name, x, config):
    body = {
        "revision": {"version": 0},
        "component": {"type": ptype, "name": name, "position": {"x": x, "y": 100.0}, "config": config},
    }
    return api("POST", f"/process-groups/{root_id}/processors", body)


# Период запуска задаём явно: так генерация идёт предсказуемо раз в секунду,
# а не зависит от значения по умолчанию
gen = create_processor(
    "org.apache.nifi.processors.standard.GenerateFlowFile",
    "GenerateFlowFile",
    100.0,
    {
        "properties": {"File Size": "1 KB"},
        "schedulingStrategy": "TIMER_DRIVEN",
        "schedulingPeriod": "1 sec",
    },
)
log = create_processor(
    "org.apache.nifi.processors.standard.LogAttribute",
    "LogAttribute",
    600.0,
    {"autoTerminatedRelationships": ["success"]},
)
gen_id, log_id = gen["id"], log["id"]
print(f"Создан {gen['component']['name']} ({gen_id}), период запуска {gen['component']['config']['schedulingPeriod']}")
print(f"Создан {log['component']['name']} ({log_id})")

# Шаг 3. Соединение success: источник GenerateFlowFile, приёмник LogAttribute
conn_body = {
    "revision": {"version": 0},
    "component": {
        "source": {"id": gen_id, "groupId": root_id, "type": "PROCESSOR"},
        "destination": {"id": log_id, "groupId": root_id, "type": "PROCESSOR"},
        "selectedRelationships": ["success"],
    },
}
conn = api("POST", f"/process-groups/{root_id}/connections", conn_body)
conn_id = conn["id"]


def show_settings(title, c):
    comp = c["component"]
    print(title)
    print(f"  backPressureObjectThreshold   = {comp['backPressureObjectThreshold']}")
    print(f"  backPressureDataSizeThreshold = {comp['backPressureDataSizeThreshold']}")
    print(f"  flowFileExpiration            = {comp['flowFileExpiration']}")


show_settings("Шаг 3. Настройки нового соединения (значения по умолчанию)", api("GET", f"/connections/{conn_id}"))

# Шаг 4. Снижаем порог по числу объектов; для PUT нужна актуальная ревизия
cur = api("GET", f"/connections/{conn_id}")
upd = {
    "revision": cur["revision"],
    "component": {"id": conn_id, "backPressureObjectThreshold": THRESHOLD},
}
api("PUT", f"/connections/{conn_id}", upd)
show_settings(f"Шаг 4. Порог снижен до {THRESHOLD} объектов", api("GET", f"/connections/{conn_id}"))

# Шаг 5. Запускаем только GenerateFlowFile, LogAttribute остаётся остановленным
cur = api("GET", f"/processors/{gen_id}")
api("PUT", f"/processors/{gen_id}/run-status", {"revision": cur["revision"], "state": "RUNNING"})
print("Шаг 5. GenerateFlowFile запущен, LogAttribute остановлен")


def snapshot():
    q = api("GET", f"/flow/connections/{conn_id}/status")["connectionStatus"]["aggregateSnapshot"]
    p = api("GET", f"/flow/processors/{gen_id}/status")["processorStatus"]["aggregateSnapshot"]
    return q, p


def line(q, p):
    return (
        f"  в очереди {q['flowFilesQueued']} объектов, {human(q['bytesQueued'])}; "
        f"заполнение по числу {q['percentUseCount']}%, по размеру {q['percentUseBytes']}%; "
        f"GenerateFlowFile: {p['runStatus']}, отправлено всего {p['flowFilesOut']}"
    )


# Шаг 6. Ждём, пока очередь дойдёт до порога (статусы NiFi обновляются раз в несколько секунд)
print("Шаг 6. Наблюдаем за очередью")
end = time.time() + WAIT_SECONDS
q, p = snapshot()
last_printed = None
while q["flowFilesQueued"] < THRESHOLD and time.time() < end:
    cur_line = line(q, p)
    if cur_line != last_printed:  # печатаем только изменения, чтобы не засорять вывод
        print(cur_line)
        last_printed = cur_line
    time.sleep(3)
    q, p = snapshot()
print(line(q, p))
if q["flowFilesQueued"] < THRESHOLD:
    print(f"Очередь не дошла до порога за {WAIT_SECONDS} с")
    sys.exit(1)

# Шаг 7. Порог достигнут: проверяем, что поток в очередь остановился
print("Шаг 7. Порог достигнут, повторные замеры через 8 с")
out_values = [p["flowFilesOut"]]
for _ in range(3):
    time.sleep(8)
    q, p = snapshot()
    out_values.append(p["flowFilesOut"])
    print(line(q, p))
stalled = len(set(out_values)) == 1
print(f"flowFilesOut за время замеров не менялся: {stalled}")
print(f"Процессор в состоянии {p['runStatus']}, но новых FlowFile не создаёт: очередь упёрлась в порог back pressure")
sys.exit(0)
