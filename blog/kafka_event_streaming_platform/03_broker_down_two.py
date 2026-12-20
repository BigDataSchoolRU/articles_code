# Kafka 4.3.2 (apache/kafka:4.3.2), confluent-kafka==2.11.1; демо написано для статьи, вывод получен на стенде compose.yaml
import sys
import time

sys.dont_write_bytecode = True
from lib.common import (wait_cluster, create_topic, produce, stop_broker, wait_under_replicated,
                        restore_all, run)


def main():
    wait_cluster()
    # Топик с min.insync.replicas=3: одной недостающей реплики хватает, чтобы увидеть NotEnoughReplicas
    create_topic("orders_isr3", 3, min_isr=3)
    create_topic("orders", 6)
    try:
        res, err = produce("orders_isr3", 9, tag="base")
        print(f"A0. три реплики в ISR, min.insync.replicas=3: {dict(res)}")

        stop_broker(3)
        wait_under_replicated("orders_isr3")
        print("A. ISR=2 при min.insync.replicas=3")

        # Без ретраев видна исходная ошибка брокера
        res, err = produce("orders_isr3", 9, conf={"retries": 0}, tag="noretry")
        print(f"A1. retries=0: {dict(res)}")
        print(f"A1. текст первой ошибки: {err}")
        bad = sum(v for k, v in res.items() if k != "OK")

        # С ретраями по умолчанию клиент повторяет запрос до delivery.timeout.ms
        t0 = time.time()
        res2, err2 = produce("orders_isr3", 9, conf={"delivery.timeout.ms": 10000}, tag="retry")
        print(f"A2. ретраи по умолчанию, delivery.timeout.ms=10000: {dict(res2)}, {time.time() - t0:.1f} с")
        print(f"A2. текст первой ошибки: {err2}")

        # Второй брокер: кворум контроллеров 1 из 3
        stop_broker(2)
        print("B. остановлены kafka3 и kafka2, жив только kafka1 (кворум контроллеров 1 из 3)")
        t0 = time.time()
        res3, err3 = produce("orders", 12, conf={"delivery.timeout.ms": 15000},
                             partitions=[0, 1, 2, 3, 4, 5], tag="two_down")
        print(f"B. топик orders (min.insync.replicas=2), по 2 сообщения в партицию: "
              f"{dict(res3)}, {time.time() - t0:.1f} с")
        print(f"B. текст первой ошибки: {err3 if err3 else '(ошибок нет)'}")
        if bad == 0:
            print("ошибка: при ISR меньше min.insync.replicas запись не упала")
            return 1
        print("ok: запись при нехватке реплик в ISR отклонена")
    finally:
        restore_all()
    return 0


run(main)
