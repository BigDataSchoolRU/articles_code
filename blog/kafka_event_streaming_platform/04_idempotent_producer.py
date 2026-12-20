# Kafka 4.3.2 (apache/kafka:4.3.2), confluent-kafka==2.11.1; демо написано для статьи, вывод получен на стенде compose.yaml
import sys
import threading
import time

sys.dont_write_bytecode = True
from lib.common import wait_cluster, create_topic, produce, read_all, leader_of, sh, run

N = 300


def run_case(name, idem):
    topic = f"idem_{name}"
    create_topic(topic, 1)
    leader = leader_of(topic, 0)
    container = f"kafka{leader}"

    def disrupt():
        # Замораживаем лидера на 4 с: ответы не приходят, клиент по таймауту повторяет запросы
        time.sleep(1.0)
        sh(["docker", "pause", container], check=False)
        time.sleep(4.0)
        sh(["docker", "unpause", container], check=False)

    th = threading.Thread(target=disrupt)
    conf = {
        "enable.idempotence": "true" if idem else "false",
        "acks": "all",
        "request.timeout.ms": 2000,
        "retry.backoff.ms": 100,
        "linger.ms": 5,
        "max.in.flight.requests.per.connection": 5,
        "delivery.timeout.ms": 60000,
    }
    th.start()
    try:
        res, err = produce(topic, N, conf=conf, pause=0.03, tag=name, timeout=90)
    finally:
        th.join()
        sh(["docker", "unpause", container], check=False)
    time.sleep(3)
    vals = read_all(topic)
    uniq = len(set(vals))
    print(f"enable.idempotence={'true' if idem else 'false'}: доставлено по отчётам {res.get('OK', 0)} из {N}, "
          f"записей в топике {len(vals)}, уникальных {uniq}, дубликатов {len(vals) - uniq}")
    return res, vals, uniq, err


def main():
    wait_cluster()
    res_f, vals_f, uniq_f, _ = run_case("plain", False)
    res_t, vals_t, uniq_t, err_t = run_case("idem", True)
    if len(vals_f) == uniq_f:
        print("без идемпотентности дубликаты в этом прогоне не воспроизвелись")
    if res_t.get("OK", 0) != N or len(vals_t) != N or uniq_t != N:
        print(f"ошибка: идемпотентный продюсер: {dict(res_t)} {err_t}")
        return 1
    print("ok: с enable.idempotence=true записей ровно столько, сколько отправлено")
    return 0


run(main)
