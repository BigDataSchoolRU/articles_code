# PostgreSQL 18.0 (образ postgres:18.0), psycopg 3.2.3, Python 3.12.7. Сценарий составлен по документации PostgreSQL (transaction-iso); вывода в файле нет, он берётся только из прогона.
"""READ COMMITTED: два одинаковых SELECT в одной транзакции видят разные данные.

Две сессии A и B это два соединения в одном процессе: так порядок шагов задан жёстко.
Параметры подключения берутся из переменных PGHOST, PGPORT, PGUSER, PGDATABASE.
"""
import sys

import psycopg


def run(cur, who, sql):
    """Печатает шаг с меткой сессии, выполняет его и возвращает строки, если они есть."""
    print(f"[{who}] {sql}")
    cur.execute(sql)
    if cur.description is None:
        return None
    rows = cur.fetchall()
    print(f"      -> {rows}")
    return rows


def main():
    # autocommit=True: psycopg сам BEGIN не шлёт, границы транзакций видны в SQL ниже
    with psycopg.connect(autocommit=True) as conn_a, psycopg.connect(autocommit=True) as conn_b:
        a = conn_a.cursor()
        b = conn_b.cursor()

        print(f"psycopg {psycopg.__version__}")
        run(b, "B", "SHOW server_version")
        # Уровень по умолчанию для новых транзакций
        run(b, "B", "SHOW default_transaction_isolation")

        # Подготовка: одна строка со счётом
        run(b, "B", "DROP TABLE IF EXISTS accounts")
        run(b, "B", "CREATE TABLE accounts (id int PRIMARY KEY, balance int NOT NULL)")
        run(b, "B", "INSERT INTO accounts VALUES (1, 100)")

        # Сессия A открывает транзакцию и читает баланс первый раз
        run(a, "A", "BEGIN")
        run(a, "A", "SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        run(a, "A", "SHOW transaction_isolation")
        first = run(a, "A", "SELECT balance FROM accounts WHERE id = 1")[0][0]

        # Сессия B меняет ту же строку; вне BEGIN оператор фиксируется сразу
        run(b, "B", "UPDATE accounts SET balance = balance - 70 WHERE id = 1")

        # Сессия A повторяет тот же запрос в той же транзакции.
        # В READ COMMITTED снимок берётся заново на каждый оператор, поэтому чужой COMMIT уже виден.
        second = run(a, "A", "SELECT balance FROM accounts WHERE id = 1")[0][0]
        run(a, "A", "COMMIT")

        print(f"первое чтение: {first}, второе чтение: {second}")
        if first == second:
            print("неповторяющееся чтение НЕ воспроизвелось")
            return 1
        print("неповторяющееся чтение воспроизведено: значения внутри одной транзакции разошлись")
        return 0


if __name__ == "__main__":
    sys.exit(main())
