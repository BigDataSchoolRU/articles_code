# langgraph==1.2.19, Python 3.12; собственный код автора: одинаковые параллельные tool_calls в одном сообщении, кэш без блокировки и с single-flight
import sys

sys.dont_write_bytecode = True

from toolcache.cache import Backend, ToolCache, make_tools, run_loop  # noqa: E402

# Одно сообщение модели с четырьмя одинаковыми вызовами: ToolNode исполняет их параллельно
SCRIPT = [[("get_weather", {"city": "Москва"})] * 4]


def run(single_flight):
    backend = Backend(delay=0.3)
    cache = ToolCache(ttl=60, single_flight=single_flight)
    results, elapsed = run_loop(SCRIPT, make_tools(backend, cache))
    return results, elapsed, backend, cache


res_n, t_n, be_n, c_n = run(False)
res_s, t_s, be_s, c_s = run(True)

print(f"без блокировки по ключу: выполнений {be_n.total()} из 4, {c_n.stats()}, {t_n:.2f} с")
print(f"single-flight:           выполнений {be_s.total()} из 4, {c_s.stats()}, {t_s:.2f} с")
print(f"результаты совпадают: {res_n == res_s}")

if res_n != res_s or len(set(res_s)) != 1:
    sys.exit("ошибка: результаты должны совпадать")
if be_s.total() != 1 or c_s.hits != 3:
    sys.exit("ошибка: single-flight должен выполнить инструмент один раз")
print("итог: single-flight сводит параллельные одинаковые вызовы к одному выполнению")
