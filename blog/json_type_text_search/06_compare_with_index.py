# ClickHouse 26.8.62.8, requests 2.32.5. Сгенерировано по брифу, до квитанционного прогона не запускалось.
import sys

sys.dont_write_bytecode = True
from lib.ch import measured, q, show, wait_ready

wait_ready()

expr = q("SELECT expr FROM system.data_skipping_indices "
         "WHERE table = 'logs' AND name = 'idx_msg'").strip()
if not expr:
    raise SystemExit("индекс idx_msg не найден, сравнивать не с чем")
print(f"выражение индекса: {expr}")


def compare(token):
    sql = f"SELECT count() FROM logs WHERE hasAllTokens({expr}, '{token}')"
    print(f"\n===== токен '{token}' =====")
    results = {}
    for label, flag in (("без индекса (use_skip_indexes=0)", 0), ("с индексом (use_skip_indexes=1)", 1)):
        st_set = {"use_skip_indexes": flag}
        show(f"EXPLAIN indexes = 1, {label}", "EXPLAIN indexes = 1 " + sql, st_set)
        measured(sql, st_set)  # прогрев
        for i in range(3):
            res, st = measured(sql, st_set)
            print(f"{label}, прогон {i + 1}: count={res}, wall={st['wall_ms']:.1f} мс, "
                  f"query_log={st['log_ms']} мс, read_rows={st['read_rows']}, read={st['read_size']}")
        results[flag] = res
    ok = results[0] == results[1]
    print(f"результаты совпадают: {ok} ({results[0]} и {results[1]})")
    return ok


ok1 = compare("deadlock")   # редкий токен, лежит кучно
ok2 = compare("timeout")    # частый токен, затрагивает почти все гранулы
if not (ok1 and ok2):
    raise SystemExit("результаты с индексом и без него расходятся")
print("OK")
