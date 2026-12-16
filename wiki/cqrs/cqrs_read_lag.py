# Версии: Python 3.12.8, psycopg 3.2.3, confluent-kafka 2.6.1, redis-py 5.2.1, PostgreSQL 17.2, Apache Kafka 3.9.0, Redis 7.4.1. Происхождение: написано для стенда wiki-cqrs, на момент сдачи файл не прогонялся, цифры задержки появятся только после первого прогона; не копия из документации.
"""Отставание модели чтения в CQRS: читаем из Redis сразу после команды и ждём, пока проекция догонит.

Файл самодостаточен: внутри есть и обработчики команд, и проектор (в фоновом потоке), и запрос.
Два раунда: проектор без паузы (естественная задержка, результат недетерминирован) и с управляемой
паузой SLOW_DELAY_MS, когда чтение сразу после команды гарантированно видит старое состояние.
"""
import json
import os
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from decimal import Decimal

import psycopg
import redis
from confluent_kafka import Consumer, KafkaError, KafkaException, Producer
from confluent_kafka.admin import AdminClient, NewTopic

PG_DSN = os.environ.get("PG_DSN", "host=postgres port=5432 dbname=shop user=postgres")
KAFKA_BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP", "kafka:19092")
REDIS_HOST = os.environ.get("REDIS_HOST", "redis")
REDIS_PORT = int(os.environ.get("REDIS_PORT", "6379"))
TOPIC = "orders.events"
GROUP_ID = "order-view-projector"
SLOW_DELAY_MS = int(os.environ.get("SLOW_DELAY_MS", "1500"))
WAIT_TIMEOUT_SEC = 30.0

DDL = (
    """
    CREATE TABLE IF NOT EXISTS orders (
        order_id   uuid PRIMARY KEY,
        customer   text NOT NULL,
        status     text NOT NULL CHECK (status IN ('new', 'paid')),
        version    integer NOT NULL DEFAULT 1,
        created_at timestamptz NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS order_items (
        order_id uuid NOT NULL REFERENCES orders (order_id),
        sku      text NOT NULL,
        qty      integer NOT NULL CHECK (qty > 0),
        price    numeric(12, 2) NOT NULL CHECK (price >= 0),
        PRIMARY KEY (order_id, sku)
    )
    """,
)


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def ensure_topic():
    admin = AdminClient({"bootstrap.servers": KAFKA_BOOTSTRAP})
    future = admin.create_topics([NewTopic(TOPIC, num_partitions=1, replication_factor=1)])[TOPIC]
    try:
        future.result(timeout=30)
    except KafkaException as exc:
        if exc.args[0].code() != KafkaError.TOPIC_ALREADY_EXISTS:
            raise


# ---------- Сторона команд: PostgreSQL + событие в Kafka ----------

def publish(producer, event):
    report = {}

    def on_delivery(err, msg):
        if err is not None:
            report["error"] = err
        else:
            report["offset"] = msg.offset()

    producer.produce(
        TOPIC,
        key=event["order_id"],
        value=json.dumps(event, ensure_ascii=False).encode("utf-8"),
        on_delivery=on_delivery,
    )
    producer.flush(30)
    if "offset" not in report:
        raise RuntimeError(f"событие не доставлено: {report.get('error', 'нет подтверждения за 30 с')}")


def place_order(conn, producer, customer, items):
    """Команда: возвращается, когда заказ зафиксирован в PostgreSQL и событие подтверждено брокером."""
    order_id = uuid.uuid4()
    with conn.transaction():
        conn.execute(
            "INSERT INTO orders (order_id, customer, status, version) VALUES (%s, %s, 'new', 1)",
            (order_id, customer),
        )
        for item in items:
            conn.execute(
                "INSERT INTO order_items (order_id, sku, qty, price) VALUES (%s, %s, %s, %s)",
                (order_id, item["sku"], item["qty"], Decimal(item["price"])),
            )
    # Запись в базу и публикация не атомарны (dual write); в проде разрыв закрывают outbox или CDC
    publish(
        producer,
        {
            "type": "OrderPlaced",
            "order_id": str(order_id),
            "version": 1,
            "customer": customer,
            "items": items,
            "occurred_at": now_iso(),
        },
    )
    return str(order_id)


def pay_order(conn, producer, order_id):
    with conn.transaction():
        row = conn.execute(
            "UPDATE orders SET status = 'paid', version = version + 1 "
            "WHERE order_id = %s AND status = 'new' RETURNING version",
            (uuid.UUID(order_id),),
        ).fetchone()
    if row is None:
        raise ValueError(f"заказ {order_id} не найден или уже оплачен")
    publish(
        producer,
        {"type": "OrderPaid", "order_id": order_id, "version": row[0], "occurred_at": now_iso()},
    )


# ---------- Проектор: Kafka -> Redis ----------

def apply_event(r, event):
    key = f"order_view:{event['order_id']}"
    raw = r.get(key)
    view = json.loads(raw) if raw else None
    # Повторная доставка отбрасывается по версии
    if view is not None and event["version"] <= view["version"]:
        return
    if event["type"] == "OrderPlaced":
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
    elif event["type"] == "OrderPaid" and view is not None:
        view["status"] = "paid"
        view["version"] = event["version"]
        view["updated_at"] = event["occurred_at"]
    else:
        return
    pipe = r.pipeline(transaction=True)
    pipe.set(key, json.dumps(view, ensure_ascii=False))
    pipe.sadd(f"customer_orders:{view['customer']}", view["order_id"])
    pipe.execute()


def projector_loop(state):
    """Фоновый проектор. Старый хвост топика догоняет без паузы, паузу применяет только к новым событиям."""
    consumer = None
    try:
        r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)
        consumer = Consumer(
            {
                "bootstrap.servers": KAFKA_BOOTSTRAP,
                "group.id": GROUP_ID,
                "auto.offset.reset": "earliest",
                "enable.auto.commit": False,
            }
        )
        consumer.subscribe([TOPIC], on_assign=lambda c, parts: state["assigned"].set())
        empty_polls = 0
        while not state["stop"].is_set():
            msg = consumer.poll(0.2)
            if msg is None:
                # Партиция назначена и 2 секунды тишины: хвост дочитан, можно мерить задержку
                if state["assigned"].is_set():
                    empty_polls += 1
                    if empty_polls >= 10:
                        state["ready"].set()
                continue
            if msg.error():
                print(f"ошибка потребителя: {msg.error()}")
                continue
            empty_polls = 0
            if state["ready"].is_set() and state["delay_ms"] > 0:
                time.sleep(state["delay_ms"] / 1000)
            apply_event(r, json.loads(msg.value()))
            consumer.commit(message=msg, asynchronous=False)
    except Exception as exc:  # ошибку потока отдаём в основной поток, иначе она потеряется
        state["error"] = exc
    finally:
        if consumer is not None:
            consumer.close()


# ---------- Сторона запросов: только Redis ----------

def get_order_view(r, order_id):
    """Запрос: один GET по ключу, без обращения к PostgreSQL и без JOIN."""
    raw = r.get(f"order_view:{order_id}")
    return json.loads(raw) if raw else None


def wait_for_view(r, order_id, predicate, t_cmd):
    """Опрашивает модель чтения раз в 5 мс. Возвращает задержку в мс от завершения команды или None."""
    while time.monotonic() - t_cmd < WAIT_TIMEOUT_SEC:
        view = get_order_view(r, order_id)
        if view is not None and predicate(view):
            return (time.monotonic() - t_cmd) * 1000
        time.sleep(0.005)
    return None


def run_round(conn, producer, r, state, delay_ms, customer):
    state["delay_ms"] = delay_ms
    print(f"--- раунд: пауза проектора {delay_ms} мс ---")
    lags = []

    # Команда 1: создать заказ, затем сразу прочитать его из модели чтения
    order_id = place_order(conn, producer, customer, [{"sku": "kafka-book", "qty": 1, "price": "1500.00"}])
    t_cmd = time.monotonic()
    view = get_order_view(r, order_id)
    read_after_ms = (time.monotonic() - t_cmd) * 1000
    write_status = conn.execute(
        "SELECT status FROM orders WHERE order_id = %s", (uuid.UUID(order_id),)
    ).fetchone()[0]
    seen = "заказа нет" if view is None else f"status={view['status']} (проекция успела)"
    print(f"PlaceOrder {order_id}: команда завершена")
    print(f"  чтение через {read_after_ms:.1f} мс: модель записи status={write_status}, модель чтения: {seen}")
    lag = wait_for_view(r, order_id, lambda v: True, t_cmd)
    if lag is None:
        print(f"  модель чтения не догнала запись за {WAIT_TIMEOUT_SEC:.0f} с")
        return None
    print(f"  заказ появился в модели чтения через {lag:.1f} мс после команды")
    lags.append(lag)

    # Команда 2: оплатить заказ. Теперь в модели чтения не пусто, а устаревшее состояние
    pay_order(conn, producer, order_id)
    t_cmd = time.monotonic()
    view = get_order_view(r, order_id)
    read_after_ms = (time.monotonic() - t_cmd) * 1000
    write_status = conn.execute(
        "SELECT status FROM orders WHERE order_id = %s", (uuid.UUID(order_id),)
    ).fetchone()[0]
    print(f"PayOrder {order_id}: команда завершена")
    print(f"  чтение через {read_after_ms:.1f} мс: модель записи status={write_status}, модель чтения: status={view['status']}")
    lag = wait_for_view(r, order_id, lambda v: v["status"] == "paid", t_cmd)
    if lag is None:
        print(f"  модель чтения не догнала запись за {WAIT_TIMEOUT_SEC:.0f} с")
        return None
    print(f"  status=paid в модели чтения через {lag:.1f} мс после команды")
    lags.append(lag)
    return lags


def main():
    ensure_topic()
    r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)
    producer = Producer({"bootstrap.servers": KAFKA_BOOTSTRAP, "enable.idempotence": True, "acks": "all"})

    state = {
        "stop": threading.Event(),
        "assigned": threading.Event(),
        "ready": threading.Event(),
        "delay_ms": 0,
        "error": None,
    }
    thread = threading.Thread(target=projector_loop, args=(state,), daemon=True)
    thread.start()

    # Ждём, пока проектор получит партицию и дочитает старые события: иначе в задержку попадёт ребаланс группы
    deadline = time.monotonic() + 90
    while not state["ready"].is_set() and state["error"] is None and time.monotonic() < deadline:
        time.sleep(0.1)
    if not state["ready"].is_set():
        print(f"проектор не вышел в рабочий режим: {state['error'] or 'нет назначения партиции за 90 с'}")
        state["stop"].set()
        return 1
    print("проектор готов: партиция назначена, старые события дочитаны")

    results = {}
    with psycopg.connect(PG_DSN, autocommit=True) as conn:
        for statement in DDL:
            conn.execute(statement)
        # Раунд 1: естественная задержка. Чтение сразу после команды может и успеть, и не успеть.
        results[0] = run_round(conn, producer, r, state, 0, "petrov")
        # Раунд 2: управляемая пауза. Отставание модели чтения видно гарантированно.
        results[SLOW_DELAY_MS] = run_round(conn, producer, r, state, SLOW_DELAY_MS, "sidorov")

    state["stop"].set()
    thread.join(timeout=15)

    print("--- итог ---")
    ok = state["error"] is None
    for delay_ms, lags in results.items():
        if lags is None:
            ok = False
            print(f"пауза {delay_ms} мс: модель чтения не догнала запись")
        else:
            print(f"пауза {delay_ms} мс: задержка модели чтения " + ", ".join(f"{lag:.1f} мс" for lag in lags))
    if state["error"] is not None:
        print(f"проектор упал: {state['error']}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
