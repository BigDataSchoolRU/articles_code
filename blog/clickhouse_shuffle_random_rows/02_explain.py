# Версии: ClickHouse 26.8.62.8 (из брифа), requests==2.32.3. Скрипт написан для статьи, не из документации.
# Сценарий: EXPLAIN для ORDER BY rand() LIMIT и проверка, что сервер делает со словом SHUFFLE в запросе.
import sys

from lib import ch

N = 1000


def main():
    ch.wait_ready()
    print("версия сервера:", ch.run("SELECT version()").strip())
    base = f"SELECT id, user_id, amount, payload FROM {ch.TABLE} ORDER BY rand() LIMIT {N}"
    print("== EXPLAIN PLAN: ORDER BY rand() ==")
    print(ch.run("EXPLAIN PLAN " + base).strip())
    print("== EXPLAIN PIPELINE: ORDER BY rand() ==")
    print(ch.run("EXPLAIN PIPELINE " + base).strip())

    # Есть ли SHUFFLE среди ключевых слов и функций сервера
    print("== SHUFFLE в системных таблицах ==")
    kw = ch.rows("SELECT count() FROM system.keywords WHERE upper(keyword) = 'SHUFFLE'")[0][0]
    print(f"system.keywords, слово SHUFFLE: {kw}")
    fn = ch.rows("SELECT name FROM system.functions WHERE name ILIKE '%shuffle%' ORDER BY name")
    print("system.functions, имена с shuffle:", ", ".join(r[0] for r in fn) or "нет")

    # Бриф не подтверждает, что SHUFFLE существует: проверяем наблюдением
    tpl, log = ch.shuffle_probe()
    for cand, ok, err in log:
        print(f"кандидат: {cand.split(' FROM ')[1]} -> {'парсер принял' if ok else 'отклонён'}")
        if err:
            print(f"  ответ сервера: {err}")
    if tpl:
        print("== EXPLAIN PLAN: запрос со словом SHUFFLE ==")
        print(ch.run("EXPLAIN PLAN " + tpl.format(t=ch.TABLE, n=N)).strip())
        c = ch.shuffle_check(tpl, n=N)
        print("== EXPLAIN SYNTAX: как сервер прочитал запрос ==")
        print(c["syntax"])
        print("== что вернул запрос со словом SHUFFLE ==")
        print(f"строк: {c['rows']}, id от {c['min']} до {c['max']}")
        print(f"два запуска вернули одни и те же id в том же порядке: {'да' if c['same'] else 'нет'}")
        print(f"SELECT SHUFFLE.id FROM {ch.TABLE} SHUFFLE работает: {'да' if c['as_alias'] else 'нет'}")
        if c["as_alias"]:
            print("итог: SHUFFLE прочитан как псевдоним таблицы, строки не перемешиваются")
        else:
            print("итог: SHUFFLE здесь не псевдоним таблицы, поведение смотрите по строкам выше")
    else:
        print("итог: на этом теге ни один кандидат синтаксиса SHUFFLE не принят")
    # Функция-массив для контекста: arrayShuffle есть как обычная функция
    try:
        print("arrayShuffle([1,2,3,4,5]):", ch.run("SELECT arrayShuffle([1,2,3,4,5])").strip())
    except ch.CHError as e:
        print(f"arrayShuffle недоступна: {e}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ch.CHError as e:
        print(f"ошибка ClickHouse: {e}")
        sys.exit(1)
