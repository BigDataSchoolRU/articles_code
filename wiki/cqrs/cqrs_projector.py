# Версии: Python 3.12.8, confluent-kafka 2.6.1, redis-py 5.2.1, Apache Kafka 3.9.0, Redis 7.4.1. Происхождение: написано для стенда wiki-cqrs, на момент сдачи файл не прогонялся, вывод появится после первого прогона; не копия из документации.
"""Проектор CQRS: читает события из Kafka и обновляет денормализованное представление заказа в Redis.

В базу записи проектор не ходит: всё нужное приходит в событии.
Демо завершается само, когда новых событий нет IDLE_EXIT_SEC секунд. В проде это бесконечный цикл.
"""
import json
import os
import sys
import time
from decimal import Decimal

import redis
from confluent_kafka import Consumer

KAFKA_BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP", "kafka:19092")
REDIS_HOST = os.environ.get("REDIS_HOST", "redis")
REDIS_PORT = int(os.environ.get("REDIS_PORT", "6379"))
TOPIC = "orders.events"
GROUP_ID = "order-view-projector"
# Управляемая пауза перед применением события: так на стенде имитируется отставание проекции
PROJECTION_DELAY_MS = int(os.environ.get("PROJECTION_DELAY_MS", "0"))
IDLE_EXIT_SEC = float(os.environ.get("IDLE_EXIT_SEC", "15"))


def apply_event(r, event):
    """Применяет событие к представлению. Возвращает False, если событие пропущено."""
    key = f"order_view:{event['order_id']}"
    raw = r.get(key)
    view = json.loads(raw) if raw else None

    # Идемпотентность: Kafka доставляет at-least-once, повтор с той же или старой версией отбрасываем.
    # Чтение и запись здесь не атомарны, но это безопасно: события одного заказа лежат в одной партиции,
    # а партицию в группе читает один потребитель.
    if view is not None and event["version"] <= view["version"]:
        return False

    if event["type"] == "OrderPlaced":
        # Итог считается один раз при проекции, а не при каждом запросе
        total = sum(Decimal(item["price"]) * item["qty"] for item in event["items"])
        view = {
            "order_id": event["order_id"],
            "customer": event["customer"],
            "status": "new",
            "items": event["items"],
            "total": str(total),
            "version": event["version"],
            "updated_at": event["occurred_at"],
        }
    elif event["type"] == "OrderPaid":
        if view is None:
            # Оплата без созданного заказа: в этом демо не бывает, но молча терять такое нельзя
            print(f"пропуск: OrderPaid для неизвестного заказа {event['order_id']}")
            return False
        view["status"] = "paid"
        view["version"] = event["version"]
        view["updated_at"] = event["occurred_at"]
    else:
        print(f"пропуск: неизвестный тип события {event['type']}")
        return False

    # Модель чтения устроена под запросы: заказ целиком по ключу и список заказов клиента без JOIN
    pipe = r.pipeline(transaction=True)
    pipe.set(key, json.dumps(view, ensure_ascii=False))
    pipe.sadd(f"customer_orders:{view['customer']}", view["order_id"])
    pipe.execute()
    return True


def main():
    r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)
    consumer = Consumer(
        {
            "bootstrap.servers": KAFKA_BOOTSTRAP,
            "group.id": GROUP_ID,
            # Новая группа читает топик с начала: так проекцию можно пересобрать с нуля
            "auto.offset.reset": "earliest",
            # Смещение фиксируем сами и только после записи в Redis
            "enable.auto.commit": False,
        }
    )
    consumer.subscribe([TOPIC])
    print(f"проектор: группа {GROUP_ID}, топик {TOPIC}, пауза {PROJECTION_DELAY_MS} мс")

    applied = skipped = 0
    order_ids = []
    last_activity = time.monotonic()
    try:
        while time.monotonic() - last_activity < IDLE_EXIT_SEC:
            msg = consumer.poll(1.0)
            if msg is None:
                continue
            if msg.error():
                print(f"ошибка потребителя: {msg.error()}")
                continue

            event = json.loads(msg.value())
            if PROJECTION_DELAY_MS > 0:
                time.sleep(PROJECTION_DELAY_MS / 1000)

            changed = apply_event(r, event)
            # Сначала запись в Redis, потом commit. Упадём между ними: событие придёт повторно
            # и будет отброшено проверкой версии.
            consumer.commit(message=msg, asynchronous=False)

            if changed:
                applied += 1
            else:
                skipped += 1
            if event["order_id"] not in order_ids:
                order_ids.append(event["order_id"])
            print(
                f"offset={msg.offset()} {event['type']} заказ={event['order_id']} "
                f"version={event['version']} {'применено' if changed else 'пропущено'}"
            )
            last_activity = time.monotonic()
    finally:
        consumer.close()

    print(f"проектор остановлен: применено {applied}, пропущено {skipped}, тишина {IDLE_EXIT_SEC:.0f} с")
    if applied + skipped == 0:
        print("новых событий не было: либо команды ещё не выполнялись, либо группа уже всё прочитала")

    # Что теперь видит сторона запросов
    for order_id in order_ids:
        view = json.loads(r.get(f"order_view:{order_id}"))
        print(f"модель чтения, order_view:{order_id}:")
        print(json.dumps(view, ensure_ascii=False, indent=2))
        members = sorted(r.smembers(f"customer_orders:{view['customer']}"))
        print(f"модель чтения, customer_orders:{view['customer']}: {members}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
