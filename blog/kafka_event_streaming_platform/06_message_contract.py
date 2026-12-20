# Kafka 4.3.2 (apache/kafka:4.3.2), confluent-kafka==2.11.1, jsonschema==4.25.1; демо написано для статьи, Schema Registry не запускался
import json
import sys

sys.dont_write_bytecode = True
from jsonschema import Draft202012Validator
from confluent_kafka import Producer
from lib.common import BOOT, wait_cluster, create_topic, read_all, run

SCHEMA = {
    "type": "object",
    "required": ["order_id", "amount", "currency", "ts"],
    "properties": {
        "order_id": {"type": "integer", "minimum": 1},
        "amount": {"type": "number", "exclusiveMinimum": 0},
        "currency": {"enum": ["RUB", "USD", "EUR"]},
        "ts": {"type": "string"},
    },
    "additionalProperties": False,
}
VALIDATOR = Draft202012Validator(SCHEMA)

MESSAGES = [
    {"order_id": 1, "amount": 10.5, "currency": "RUB", "ts": "2026-12-20T10:00:00Z"},
    {"order_id": 2, "amount": 99, "currency": "USD", "ts": "2026-12-20T10:00:01Z"},
    {"order_id": 3, "amount": 5, "currency": "EUR", "ts": "2026-12-20T10:00:02Z"},
    {"order_id": 4, "amount": 7.0, "currency": "RUB"},                                   # нет ts
    {"order_id": "5", "amount": 7.0, "currency": "RUB", "ts": "2026-12-20T10:00:04Z"},    # order_id строкой
    {"order_id": 6, "amount": -1, "currency": "GBP", "ts": "2026-12-20T10:00:05Z"},      # сумма и валюта
    {"order_id": 7, "amount": 1, "currency": "RUB", "ts": "x", "promo": "Y"},            # лишнее поле
]


class ContractError(Exception):
    pass


def check(msg):
    errs = sorted(VALIDATOR.iter_errors(msg), key=lambda e: list(e.path))
    if errs:
        raise ContractError("; ".join(f"{'/'.join(map(str, e.path)) or '<root>'}: {e.message}" for e in errs))


class ContractProducer:
    """Проверяет сообщение по схеме до отправки; невалидное в брокер не попадает."""

    def __init__(self, topic):
        self.topic = topic
        self.p = Producer({"bootstrap.servers": BOOT, "acks": "all"})
        self.sent = 0

    def send(self, msg):
        check(msg)
        self.p.produce(self.topic, value=json.dumps(msg).encode())
        self.sent += 1

    def close(self):
        self.p.flush(30)


def main():
    # Часть 1: проверка без брокера
    print("--- часть 1: проверка схемы без брокера")
    valid = []
    for m in MESSAGES:
        try:
            check(m)
            valid.append(m)
            print(f"order_id={m.get('order_id')!r}: валидно")
        except ContractError as e:
            print(f"order_id={m.get('order_id')!r}: отклонено: {e}")
    print(f"валидных {len(valid)} из {len(MESSAGES)}")

    # Часть 2: отправка через ContractProducer, нужен стенд
    print("--- часть 2: отправка в топик orders_contract")
    wait_cluster()
    create_topic("orders_contract", 3)
    cp = ContractProducer("orders_contract")
    rejected = 0
    for m in MESSAGES:
        try:
            cp.send(m)
        except ContractError:
            rejected += 1
    cp.close()
    vals = read_all("orders_contract")
    print(f"отправлено {cp.sent}, отклонено до отправки {rejected}, записей в топике {len(vals)}")
    if len(vals) != len(valid) or rejected != len(MESSAGES) - len(valid):
        print("ошибка: число записей в топике не совпало с числом валидных")
        return 1
    print("ok: в топик попали только валидные сообщения")
    return 0


run(main)
