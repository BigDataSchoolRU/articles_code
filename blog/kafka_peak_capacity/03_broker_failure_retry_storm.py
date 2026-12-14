# Kafka 4.3.2 + confluent-kafka 2.11.1, отказ kafka3 затем kafka2 при min.insync.replicas=2, сценарий из брифа kafka_peak_capacity
import json
import sys
import threading
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from confluent_kafka import Producer  # noqa: E402

from lib.kafka_tools import (BOOTSTRAP, TOPIC, describe, isr_summary, sh, ts,  # noqa: E402
                             wait_ready)

RATE = 200  # сообщений в секунду
WATCH = {"NOT_ENOUGH_REPLICAS", "NOT_ENOUGH_REPLICAS_AFTER_APPEND", "_MSG_TIMED_OUT", "REQUEST_TIMED_OUT"}

state = {"phase": "baseline"}
ok_by_phase = Counter()
err_by_phase = {}
err_total = Counter()
retries_prev = {}


def on_delivery(err, msg):
    # delivery report: считаем успехи и ошибки по имени кода
    ph = state["phase"]
    if err is None:
        ok_by_phase[ph] += 1
    else:
        err_by_phase.setdefault(ph, Counter())[err.name()] += 1
        err_total[err.name()] += 1


def on_stats(raw):
    # statistics.interval.ms=1000: txretries по брокерам, печатаем дельту за секунду
    st = json.loads(raw)
    per, total, delta = {}, 0, 0
    for name, b in st.get("brokers", {}).items():
        if b.get("nodeid", -1) < 0:
            continue  # bootstrap-записи без nodeid
        n = int(b.get("txretries", 0))
        key = f"b{b['nodeid']}"
        per[key] = n
        total += n
        delta += n - retries_prev.get(key, 0)
        retries_prev[key] = n
    print(f"[{ts()}] stats {state['phase']}: txretries={total} (+{delta}/с) {per} "
          f"queue={st.get('msg_cnt')}", flush=True)


p = Producer({
    "bootstrap.servers": BOOTSTRAP,
    "acks": "all",
    "request.timeout.ms": 3000,
    "delivery.timeout.ms": 45000,
    "retry.backoff.ms": 100,
    "retry.backoff.max.ms": 1000,
    "statistics.interval.ms": 1000,
    "stats_cb": on_stats,
})

seq = 0


def produce_for(seconds=None, until=None):
    """Шлём RATE msg/s, пока не истечёт время или не завершится фоновая задача."""
    global seq
    t0 = time.time()
    while True:
        if seconds is not None and time.time() - t0 >= seconds:
            break
        if until is not None and not until.is_alive():
            break
        tick = time.time()
        for _ in range(RATE // 10):
            try:
                p.produce(TOPIC, key=str(seq % 64), value=f"m{seq}", on_delivery=on_delivery)
                seq += 1
            except BufferError:
                p.poll(0.05)
        p.poll(0)
        time.sleep(max(0.0, 0.1 - (time.time() - tick)))
    return time.time() - t0


def bg(fn, *a):
    t = threading.Thread(target=fn, args=a, daemon=True)
    t.start()
    return t


def docker_cmd(action, name, sink):
    rc, out = sh(["docker", action, name], 90)
    sink.append((rc, out))


def phase(name):
    state["phase"] = name
    print(f"\n[{ts()}] === фаза {name} ===", flush=True)


def watch_isr(seconds, step=5):
    """Несколько describe в фоне, пока продюсер шлёт."""
    res = []

    def job():
        t0 = time.time()
        while time.time() - t0 < seconds:
            rc, out, parts = describe(timeout=12)
            line = isr_summary(parts) if parts else out[-300:]
            res.append((round(time.time() - t0), parts))
            print(f"[{ts()}] +{round(time.time() - t0)}с describe rc={rc}: {line}", flush=True)
            time.sleep(step)
    produce_for(until=bg(job))
    return res


def phase_report(name):
    print(f"[{ts()}] итог {name}: доставлено={ok_by_phase[name]} ошибки={dict(err_by_phase.get(name, {}))}")


ok_ready, why = wait_ready()
if not ok_ready:
    print(f"кластер не готов: {why}")
    sys.exit(1)

rc_final = 0
t_storm = None
try:
    # Фаза 1: базовая нагрузка
    phase("baseline")
    produce_for(10)
    p.flush(15)
    phase_report("baseline")

    # Фаза 2: гасим kafka3, ISR должен сжаться до 2, запись идёт
    phase("stop_kafka3")
    sink = []
    produce_for(until=bg(docker_cmd, "stop", "kafka3", sink))
    print(f"[{ts()}] docker stop kafka3 rc={sink[0][0]}")
    t_k3 = time.time()
    snaps = watch_isr(40)
    for sec, parts in snaps:
        if parts and all(len(x["isr"]) <= 2 for x in parts):
            print(f"[{ts()}] ISR сжался до 2 у всех партиций примерно через {sec} с после stop")
            break
    print(f"[{ts()}] с остановки kafka3 прошло {time.time() - t_k3:.0f} с")
    phase_report("stop_kafka3")

    # Фаза 3: гасим kafka2, ISR=1 < min.insync.replicas=2, ждём ошибок и шторм ретраев
    phase("stop_kafka2")
    sink = []
    produce_for(until=bg(docker_cmd, "stop", "kafka2", sink))
    print(f"[{ts()}] docker stop kafka2 rc={sink[0][0]}")
    t_storm = time.time()
    watch_isr(55, step=10)  # дольше delivery.timeout.ms=45000, чтобы увидеть _MSG_TIMED_OUT
    phase_report("stop_kafka2")
finally:
    # Фаза 4: поднимаем брокеры в любом исходе
    phase("recovery")
    for b in ("kafka2", "kafka3"):
        sink = []
        produce_for(until=bg(docker_cmd, "start", b, sink))
        print(f"[{ts()}] docker start {b} rc={sink[0][0]} {sink[0][1][-200:] if sink[0][0] else ''}")

t_start = time.time()
full = {"t": None}


def wait_full():
    while time.time() - t_start < 240:
        rc, out, parts = describe(timeout=12)
        print(f"[{ts()}] +{time.time() - t_start:.0f}с ISR: {isr_summary(parts) if parts else out[-300:]}", flush=True)
        if len(parts) == 6 and all(len(x["isr"]) == 3 for x in parts):
            full["t"] = time.time() - t_start
            return
        time.sleep(3)


produce_for(until=bg(wait_full))
if full["t"] is not None:
    print(f"[{ts()}] ISR расширился до 3 у всех партиций через {full['t']:.1f} с после docker start")
else:
    print("ISR не восстановился за 240 с")
    rc_final = 1

state["phase"] = "after_recovery"
produce_for(10)
left = p.flush(60)
phase_report("recovery")
phase_report("after_recovery")

print("\n=== сводка delivery report ===")
for code in sorted(WATCH):
    print(f"{code}: {err_total.get(code, 0)}")
other = {k: v for k, v in err_total.items() if k not in WATCH}
print(f"прочие коды: {other}")
print(f"txretries по брокерам (накопительно): {retries_prev}")
print(f"отправлено={seq} не доставлено из очереди после flush={left}")

if ok_by_phase["baseline"] == 0:
    print("базовая доставка не прошла")
    rc_final = 1
if sum(err_by_phase.get("stop_kafka2", {}).values()) == 0:
    print("при ISR<2 ошибок доставки не наблюдали")
    rc_final = 1
if ok_by_phase["after_recovery"] == 0:
    print("после восстановления доставка не возобновилась")
    rc_final = 1
sys.exit(rc_final)
