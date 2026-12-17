# Версии: ClickHouse 26.8.62.8 (из брифа), requests==2.32.3. Скрипт написан для статьи, не из документации.
# Сценарий: граничные случаи. Рост памяти ORDER BY rand() LIMIT N вместе с N, упор в max_memory_usage,
# проверка равномерности выборки у каждого способа.
import re
import sys

from lib import ch

COLS = "id, user_id, amount, payload"
TOTAL = 20_000_000


def avg_id(sql):
    return float(ch.rows(f"SELECT avg(id) FROM ({sql})")[0][0])


def main():
    ch.wait_ready()
    print("== память и время при разном N ==")
    for n in (10, 1000, 100_000, 2_000_000):
        qid = ch.new_id(f"n{n}")
        ch.run(f"SELECT {COLS} FROM {ch.TABLE} ORDER BY rand() LIMIT {n} FORMAT Null", query_id=qid)
        m = ch.log_metrics(qid)
        print(f"N={n}: {m['ms']} мс, память {ch.fmt_bytes(m['mem'])}, прочитано {ch.fmt_bytes(m['read_bytes'])}")

    print("== упор в max_memory_usage = 64 МБ при N = 2000000 ==")
    try:
        ch.run(
            f"SELECT {COLS} FROM {ch.TABLE} ORDER BY rand() LIMIT 2000000 FORMAT Null",
            settings={"max_memory_usage": 64 * 1024 * 1024},
        )
        print("запрос уложился в лимит 64 МБ")
    except ch.CHError as e:
        # Из ответа сервера берём код и имя ошибки: остальной текст содержит путь к куску на диске
        text = str(e)
        code = re.search(r"Code: (\d+)", text)
        name = re.search(r"\(([A-Z_]{5,})\)", text)
        print(
            "ошибка (ожидаемая граница): "
            f"Code: {code.group(1) if code else 'нет'}, {name.group(1) if name else 'имя не найдено'}"
        )

    expected = (TOTAL - 1) / 2
    print("== равномерность ORDER BY rand(): среднее id по 5 выборкам из 10000 строк ==")
    for i in range(5):
        avg = avg_id(f"SELECT id FROM {ch.TABLE} ORDER BY rand() LIMIT 10000")
        dev = abs(avg - expected) / expected * 100
        print(f"выборка {i + 1}: avg(id) = {avg:.0f}, ожидание {expected:.0f}, отклонение {dev:.2f}%")

    print("== равномерность random_keys: среднее id по 5 выборкам из 10000 строк ==")
    for i in range(5):
        sql = ch.random_keys_sql("id", n=10000, total=TOTAL)
        r = ch.rows(f"SELECT count(), avg(id) FROM ({sql})")[0]
        dev = abs(float(r[1]) - expected) / expected * 100
        print(f"выборка {i + 1}: строк {r[0]}, avg(id) = {float(r[1]):.0f}, отклонение {dev:.2f}%")

    print("== filter_rand: среднее и максимум id первых 1000 прошедших строк ==")
    for mod in (20000, 100):
        r = ch.rows(
            f"SELECT avg(id), max(id) FROM (SELECT id FROM {ch.TABLE} WHERE rand() % {mod} = 0 LIMIT 1000)"
        )[0]
        print(
            f"rand() % {mod} = 0: avg(id) = {float(r[0]):.0f}, max(id) = {r[1]}, "
            f"ожидание среднего при равномерной выборке {expected:.0f}"
        )

    tpl, _ = ch.shuffle_probe()
    if tpl:
        print("== запрос со словом SHUFFLE: среднее id 1000 строк ==")
        avg = avg_id(tpl.format(t=ch.TABLE, n=1000))
        print(f"avg(id) = {avg:.1f}, ожидание при равномерной выборке {expected:.0f}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ch.CHError as e:
        print(f"ошибка ClickHouse: {e}")
        sys.exit(1)
