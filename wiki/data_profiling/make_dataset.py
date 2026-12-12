# pandas 3.0.5, Python 3.12.13, прогнано на стенде 2026-12-12
"""Генерирует customers.csv и orders.csv с намеренными дефектами для демо профилирования."""
import random
from pathlib import Path

import pandas as pd

random.seed(42)
OUT = Path(__file__).resolve().parent / "data"
OUT.mkdir(exist_ok=True)

# Город однозначно задаёт регион: это функциональная зависимость city -> region
CITIES = {
    "Москва": "Центральный", "Тверь": "Центральный",
    "Казань": "Приволжский", "Самара": "Приволжский",
    "Екатеринбург": "Уральский", "Новосибирск": "Сибирский",
}

# --- Клиенты -----------------------------------------------------------
rows = []
for cid in range(1, 801):
    city = random.choice(list(CITIES))
    digits = "".join(random.choice("0123456789") for _ in range(7))
    phone = f"+7 (9{digits[:2]}) {digits[2:5]}-{digits[5:7]}-{random.randint(10, 99)}"
    rows.append({"customer_id": cid, "city": city, "region": CITIES[city],
                 "phone": phone, "email": f"user{cid}@example.ru"})
customers = pd.DataFrame(rows)

# Дефект 1: у 15 клиентов регион не совпадает с городом (нарушение зависимости)
for i in random.sample(range(len(customers)), 15):
    customers.loc[i, "region"] = "Сибирский" if customers.loc[i, "region"] != "Сибирский" else "Уральский"
# Дефект 2: 120 телефонов записаны другим форматом, без пробелов и скобок
for i in random.sample(range(len(customers)), 120):
    customers.loc[i, "phone"] = "89" + "".join(random.choice("0123456789") for _ in range(9))
# Дефект 3: 40 пустых email
for i in random.sample(range(len(customers)), 40):
    customers.loc[i, "email"] = None

# --- Заказы ------------------------------------------------------------
rows = []
for oid in range(1, 5001):
    d = f"2026-{random.randint(1, 11):02d}-{random.randint(1, 28):02d}"
    rows.append({"order_id": oid,
                 "customer_id": random.randint(1, 800),
                 "order_date": d,
                 "status": random.choice(["paid", "shipped", "cancelled"]),
                 "amount": round(random.lognormvariate(8, 0.6), 2)})
orders = pd.DataFrame(rows)

# Дефект 4: 12 повторяющихся order_id (первичный ключ уже не ключ)
for i in random.sample(range(1, len(orders)), 12):
    orders.loc[i, "order_id"] = orders.loc[i - 1, "order_id"]
# Дефект 5: 25 заказов ссылаются на несуществующих клиентов 801..830
for i in random.sample(range(len(orders)), 25):
    orders.loc[i, "customer_id"] = random.randint(801, 830)
# Дефект 6: 60 дат в формате ДД.ММ.ГГГГ вместо ISO
for i in random.sample(range(len(orders)), 60):
    y, m, dd = orders.loc[i, "order_date"].split("-")
    orders.loc[i, "order_date"] = f"{dd}.{m}.{y}"
# Дефект 7: 20 отрицательных сумм и 30 статусов в верхнем регистре
for i in random.sample(range(len(orders)), 20):
    orders.loc[i, "amount"] = -orders.loc[i, "amount"]
for i in random.sample(range(len(orders)), 30):
    orders.loc[i, "status"] = orders.loc[i, "status"].upper()

customers.to_csv(OUT / "customers.csv", index=False)
orders.to_csv(OUT / "orders.csv", index=False)
print(f"customers.csv: {len(customers)} строк, orders.csv: {len(orders)} строк")
