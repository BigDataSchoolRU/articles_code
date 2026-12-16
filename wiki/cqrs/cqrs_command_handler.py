# Версии: Python 3.12.8, psycopg 3.2.3, confluent-kafka 2.6.1, PostgreSQL 17.2, Apache Kafka 3.9.0. Происхождение: написано для стенда wiki-cqrs, на момент сдачи файл не прогонялся, вывод появится после первого прогона; не копия из документации.
"""Сторона команд CQRS: команда меняет модель записи в PostgreSQL и публикует событие в Kafka.

Модель чтения этот файл не трогает вообще: о Redis обработчик команд не знает.
"""
import json
import os
import sys
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal

import psycopg
from confluent_kafka import KafkaError, KafkaException, Producer
from confluent_kafka.admin import AdminClient, NewTopic

PG_DSN = os.environ.get("PG_DSN", "host=postgres port=5432 dbname=shop user=postgres")
KAFKA_BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP", "kafka:19092")
TOPIC = "orders.events"

# Модель записи нормализована и хранит инварианты: это схема для изменений, а не для выборок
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


# Команда это намерение изменить состояние. Данных для чтения она не возвращает.
@dataclass(frozen=True)
class PlaceOrder:
    customer: str
    items: list  # [{"sku": "...", "qty": 1, "price": "100.00"}]


@dataclass(frozen=True)
class PayOrder:
    order_id: str


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def ensure_topic():
    """Создаём топик явно, чтобы не зависеть от автосоздания на брокере."""
    admin = AdminClient({"bootstrap.servers": KAFKA_BOOTSTRAP})
    future = admin.create_topics([NewTopic(TOPIC, num_partitions=1, replication_factor=1)])[TOPIC]
    try:
        future.result(timeout=30)
        print(f"топик {TOPIC} создан")
    except KafkaException as exc:
        if exc.args[0].code() != KafkaError.TOPIC_ALREADY_EXISTS:
            raise
        print(f"топик {TOPIC} уже есть")


def publish(producer, event):
    """Публикуем событие и ждём подтверждения брокера. Ключ это order_id: порядок событий одного заказа сохраняется."""
    report = {}

    def on_delivery(err, msg):
        if err is not None:
            report["error"] = err
        else:
            report["partition"] = msg.partition()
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
    return report


def handle_place_order(conn, producer, cmd):
    # Проверка инвариантов живёт на стороне записи
    if not cmd.items:
        raise ValueError("заказ без позиций")
    order_id = uuid.uuid4()

    # Шаг 1. Транзакция в модели записи
    with conn.transaction():
        conn.execute(
            "INSERT INTO orders (order_id, customer, status, version) VALUES (%s, %s, 'new', 1)",
            (order_id, cmd.customer),
        )
        for item in cmd.items:
            conn.execute(
                "INSERT INTO order_items (order_id, sku, qty, price) VALUES (%s, %s, %s, %s)",
                (order_id, item["sku"], item["qty"], Decimal(item["price"])),
            )

    # Шаг 2. Событие в Kafka. Событие несёт всё, что нужно проекции, чтобы проектор не ходил в базу записи.
    # Внимание: запись в базу и публикация это две разные операции (dual write). Если процесс упадёт
    # между ними, событие потеряется и модель чтения не догонит запись. В проде этот разрыв закрывают
    # таблицей outbox или CDC. Здесь упрощено намеренно, чтобы был виден сам поток.
    event = {
        "type": "OrderPlaced",
        "order_id": str(order_id),
        "version": 1,
        "customer": cmd.customer,
        "items": cmd.items,
        "occurred_at": now_iso(),
    }
    return str(order_id), publish(producer, event)


def handle_pay_order(conn, producer, cmd):
    with conn.transaction():
        row = conn.execute(
            "UPDATE orders SET status = 'paid', version = version + 1 "
            "WHERE order_id = %s AND status = 'new' RETURNING version",
            (uuid.UUID(cmd.order_id),),
        ).fetchone()
    if row is None:
        raise ValueError(f"заказ {cmd.order_id} не найден или уже оплачен")

    # Версия из модели записи едет в событии: по ней проектор отбросит повторную доставку
    event = {
        "type": "OrderPaid",
        "order_id": cmd.order_id,
        "version": row[0],
        "occurred_at": now_iso(),
    }
    return publish(producer, event)


def main():
    ensure_topic()
    producer = Producer({"bootstrap.servers": KAFKA_BOOTSTRAP, "enable.idempotence": True, "acks": "all"})

    # autocommit=True, чтобы блоки conn.transaction() были настоящими транзакциями, а не savepoint
    with psycopg.connect(PG_DSN, autocommit=True) as conn:
        for statement in DDL:
            conn.execute(statement)

        place = PlaceOrder(
            customer="ivanov",
            items=[
                {"sku": "kafka-book", "qty": 2, "price": "1500.00"},
                {"sku": "redis-mug", "qty": 1, "price": "490.50"},
            ],
        )
        order_id, report = handle_place_order(conn, producer, place)
        print(f"команда PlaceOrder: заказ {order_id}, событие OrderPlaced partition={report['partition']} offset={report['offset']}")

        report = handle_pay_order(conn, producer, PayOrder(order_id=order_id))
        print(f"команда PayOrder: заказ {order_id}, событие OrderPaid partition={report['partition']} offset={report['offset']}")

        # Состояние модели записи: две таблицы, итог заказа нигде не хранится
        order = conn.execute(
            "SELECT customer, status, version FROM orders WHERE order_id = %s", (uuid.UUID(order_id),)
        ).fetchone()
        items = conn.execute(
            "SELECT sku, qty, price FROM order_items WHERE order_id = %s ORDER BY sku", (uuid.UUID(order_id),)
        ).fetchall()
        print(f"модель записи, orders: customer={order[0]} status={order[1]} version={order[2]}")
        for sku, qty, price in items:
            print(f"модель записи, order_items: sku={sku} qty={qty} price={price}")

    print("модель чтения пока не обновлялась: события лежат в Kafka и ждут проектора")
    return 0


if __name__ == "__main__":
    sys.exit(main())
