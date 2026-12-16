# PostgreSQL 18.0 (образ postgres:18.0), psycopg 3.2.3, Python 3.12.7. Сценарий составлен по документации PostgreSQL (transaction-iso); вывода в файле нет, он берётся только из прогона.
"""SERIALIZABLE: тот же write skew заканчивается ошибкой SQLSTATE 40001, клиент повторяет транзакцию.

Инвариант приложения: на дежурстве остаётся хотя бы один врач.
Сессия A читает, в этот момент сессия B целиком проводит свою транзакцию, затем A пишет.
СУБД откатывает A с ошибкой сериализации. Повтор читает уже новые данные и принимает другое решение.
Параметры подключения берутся из переменных PGHOST, PGPORT, PGUSER, PGDATABASE.
"""
import random
import sys
import time

import psycopg

MAX_ATTEMPTS = 3
COUNT_ON_CALL = "SELECT count(*) FROM doctors WHERE on_call"

# Сколько раз каждая сессия получила 40001
failures = {"A": 0, "B": 0}


def run(cur, who, sql, params=None):
    """Печатает шаг с меткой сессии, выполняет его и возвращает строки, если они есть."""
    shown = sql if params is None else f"{sql}  параметры={params}"
    print(f"[{who}] {shown}")
    cur.execute(sql, params)
    if cur.description is None:
        return None
    rows = cur.fetchall()
    print(f"      -> {rows}")
    return rows


def go_off_call(conn, who, name, between=None):
    """Снимает врача с дежурства, если после этого кто-то остаётся. Повторяет транзакцию при 40001.

    between вызывается на первой попытке между чтением и записью:
    так в демо задаётся параллельная транзакция другой сессии.
    Возвращает True, если врач снят, и False, если приложение отказало.
    """
    cur = conn.cursor()
    for attempt in range(1, MAX_ATTEMPTS + 1):
        print(f"--- сессия {who}, попытка {attempt}")
        try:
            run(cur, who, "BEGIN")
            run(cur, who, "SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
            on_call = run(cur, who, COUNT_ON_CALL)[0][0]
            if on_call < 2:
                # Проверка инварианта на свежих данных: снимать больше некого
                run(cur, who, "ROLLBACK")
                print(f"--- сессия {who}: отказ, на дежурстве всего {on_call}")
                return False
            if between is not None and attempt == 1:
                between()
            run(cur, who, "UPDATE doctors SET on_call = false WHERE name = %s", (name,))
            # Ошибка сериализации может прийти и на UPDATE, и на COMMIT, поэтому оба шага внутри try
            run(cur, who, "COMMIT")
            print(f"--- сессия {who}: зафиксировано")
            return True
        except psycopg.errors.SerializationFailure as exc:
            failures[who] += 1
            print(f"      !! SQLSTATE {exc.sqlstate}: {exc.diag.message_primary}")
            # Транзакция уже недействительна: закрываем её и начинаем заново целиком, вместе с чтением
            run(cur, who, "ROLLBACK")
            # Короткая пауза со случайной добавкой, чтобы конкуренты не столкнулись повторно
            time.sleep(0.05 * attempt + random.uniform(0, 0.05))
    raise RuntimeError(f"сессия {who}: транзакция не прошла за {MAX_ATTEMPTS} попыток")


def main():
    # autocommit=True: psycopg сам BEGIN не шлёт, границы транзакций видны в SQL
    with psycopg.connect(autocommit=True) as conn_a, psycopg.connect(autocommit=True) as conn_b:
        setup = conn_b.cursor()

        print(f"psycopg {psycopg.__version__}")
        run(setup, "B", "SHOW server_version")

        # Подготовка: два врача, оба на дежурстве
        run(setup, "B", "DROP TABLE IF EXISTS doctors")
        run(setup, "B", "CREATE TABLE doctors (name text PRIMARY KEY, on_call boolean NOT NULL)")
        run(setup, "B", "INSERT INTO doctors VALUES ('alice', true), ('bob', true)")

        # A снимает alice; между её чтением и записью B целиком снимает bob
        done_a = go_off_call(
            conn_a, "A", "alice",
            between=lambda: go_off_call(conn_b, "B", "bob"),
        )

        left = run(setup, "B", COUNT_ON_CALL)[0][0]
        run(setup, "B", "SELECT name, on_call FROM doctors ORDER BY name")

        print(f"ошибок 40001: A={failures['A']}, B={failures['B']}; alice снята: {done_a}; на дежурстве: {left}")
        ok = True
        if failures["A"] + failures["B"] == 0:
            print("ошибка сериализации НЕ воспроизвелась")
            ok = False
        if left >= 1:
            print("инвариант сохранён: после повтора транзакции на дежурстве кто-то остался")
        else:
            print("инвариант нарушен: write skew прошёл и в SERIALIZABLE")
            ok = False
        return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
