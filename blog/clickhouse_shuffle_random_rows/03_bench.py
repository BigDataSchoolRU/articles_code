# Версии: ClickHouse 26.8.62.8 (из брифа), requests==2.32.3. Скрипт написан для статьи, не из документации.
# Сценарий: 5 прогонов каждого способа выбрать N случайных строк, метрики из system.query_log.
import statistics
import sys

from lib import ch

N = 1000
RUNS = 5
TOTAL = 20_000_000
COLS = "id, user_id, amount, payload"


def variants():
    v = [("order_by_rand", f"SELECT {COLS} FROM {ch.TABLE} ORDER BY rand() LIMIT {N}")]
    tpl, _ = ch.shuffle_probe()
    if tpl:
        c = ch.shuffle_check(tpl, n=N)
        if c["as_alias"]:
            # Не способ случайной выборки: SHUFFLE здесь псевдоним таблицы, запрос равен LIMIT без сортировки.
            # В замере оставлен как контрольная строка: столько стоит чтение первых N строк.
            v.append(("shuffle_alias", tpl.format(t=ch.TABLE, n=N)))
        else:
            v.append(("shuffle", tpl.format(t=ch.TABLE, n=N)))
    else:
        print("SHUFFLE не принят сервером, сравниваем с доступными альтернативами без сортировки")
    # Фильтр по rand() без сортировки. Берёт первые N прошедших строк.
    v.append(("filter_rand", f"SELECT {COLS} FROM {ch.TABLE} WHERE rand() % 20000 = 0 LIMIT {N}"))
    # Случайные значения первичного ключа: читаются только нужные гранулы.
    v.append(("random_keys", ch.random_keys_sql(COLS, n=N, total=TOTAL)))
    return v


def main():
    ch.wait_ready()
    print("версия сервера:", ch.run("SELECT version()").strip())
    summary = []
    for label, sql in variants():
        print(f"== {label}: {sql}")
        ms, mem, rr, rb, got = [], [], [], [], []
        for i in range(RUNS):
            qid = ch.new_id(label)
            out = ch.run(sql + " FORMAT TabSeparated", query_id=qid)
            got.append(len(out.splitlines()))
            m = ch.log_metrics(qid)
            ms.append(m["ms"]); mem.append(m["mem"]); rr.append(m["read_rows"]); rb.append(m["read_bytes"])
            print(
                f"прогон {i + 1}: {m['ms']} мс, память {ch.fmt_bytes(m['mem'])}, "
                f"прочитано строк {m['read_rows']}, байт {ch.fmt_bytes(m['read_bytes'])}, вернул строк {got[-1]}"
            )
        summary.append((label, statistics.median(ms), statistics.median(mem), statistics.median(rr), statistics.median(rb)))
    print("== медианы по 5 прогонам ==")
    for label, ms, mem, rr, rb in summary:
        print(f"{label}: {ms:.0f} мс, память {ch.fmt_bytes(mem)}, строк {rr:.0f}, прочитано {ch.fmt_bytes(rb)}")
    base = summary[0][1]
    for label, ms, *_ in summary[1:]:
        if ms > 0:
            note = " (не случайная выборка, контрольная строка)" if label == "shuffle_alias" else ""
            print(f"{label} относительно order_by_rand по времени: {base / ms:.2f}x{note}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ch.CHError as e:
        print(f"ошибка ClickHouse: {e}")
        sys.exit(1)
