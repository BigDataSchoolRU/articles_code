# PostgreSQL 18.0 (образ postgres:18.0), psycopg 3.2.3, Python 3.12.7. Сценарий составлен по документации PostgreSQL (transaction-iso); вывода в файле нет, он берётся только из прогона.
"""REPEATABLE READ: снимок стабилен, но write skew проходит.

Инвариант приложения: на дежурстве остаётся хотя бы один врач.
Каждая транзакция проверяет инвариант по своему снимку и снимает с дежурства свою строку.
Строки разные, конфликта записи нет, обе транзакции фиксируются, инвариант нарушен.
Параметры подключения берутся из переменных PGHOST, PGPORT, PGUSER, PGDATABASE.
"""
import sys

import psycopg

COUNT_ON_CALL = "SELECT count(*) FROM doctors WHERE on_call"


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

        # Подготовка: два врача, оба на дежурстве
        run(b, "B", "DROP TABLE IF EXISTS doctors")
        run(b, "B", "CREATE TABLE doctors (name text PRIMARY KEY, on_call boolean NOT NULL)")
        run(b, "B", "INSERT INTO doctors VALUES ('alice', true), ('bob', true)")

        # Обе сессии открывают транзакции и проверяют инвариант.
        # Снимок REPEATABLE READ фиксируется на первом запросе транзакции, а не на BEGIN.
        run(a, "A", "BEGIN")
        run(a, "A", "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        seen_a_first = run(a, "A", COUNT_ON_CALL)[0][0]

        run(b, "B", "BEGIN")
        run(b, "B", "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        run(b, "B", COUNT_ON_CALL)

        # B видит двоих дежурных, снимает с дежурства bob и фиксирует транзакцию
        run(b, "B", "UPDATE doctors SET on_call = false WHERE name = 'bob'")
        run(b, "B", "COMMIT")

        # A читает ещё раз: чужой COMMIT уже есть, но снимок A прежний
        seen_a_second = run(a, "A", COUNT_ON_CALL)[0][0]

        # A по своему снимку тоже видит двоих и снимает с дежурства alice.
        # Строка другая, поэтому ошибки одновременного обновления нет.
        run(a, "A", "UPDATE doctors SET on_call = false WHERE name = 'alice'")
        run(a, "A", "COMMIT")

        # Итог после обеих фиксаций
        left = run(b, "B", COUNT_ON_CALL)[0][0]
        run(b, "B", "SELECT name, on_call FROM doctors ORDER BY name")

        ok = True
        print(f"A до чужого COMMIT: {seen_a_first}, A после чужого COMMIT: {seen_a_second}")
        if seen_a_first == seen_a_second:
            print("снимок стабилен: повторное чтение в REPEATABLE READ дало тот же результат")
        else:
            print("снимок НЕ стабилен: повторное чтение изменилось")
            ok = False

        print(f"на дежурстве осталось: {left}")
        if left == 0:
            print("write skew воспроизведён: обе транзакции зафиксированы, инвариант нарушен")
        else:
            print("write skew НЕ воспроизвёлся")
            ok = False
        return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
