# langgraph==1.2.19, Python 3.12; собственный код автора: базовый путь, один сценарий на цикле ToolNode без кэша и с кэшем
import sys

sys.dont_write_bytecode = True

from toolcache.cache import Backend, ToolCache, make_tools, run_loop  # noqa: E402

# Скрипт модели: повторы одних и тех же вызовов между шагами цикла
SCRIPT = [
    [("get_weather", {"city": "Москва"}), ("search_docs", {"query": "kafka", "limit": 3})],
    [("get_weather", {"city": "Москва"})],
    [("search_docs", {"query": "kafka", "limit": 3})],
    [("get_weather", {"city": "Казань"})],
    [("get_weather", {"city": "Москва"}), ("search_docs", {"query": "spark", "limit": 2})],
    [("search_docs", {"query": "kafka", "limit": 3})],
]
REQUESTED = sum(len(s) for s in SCRIPT)


def run(use_cache):
    backend = Backend(delay=0.2)
    cache = ToolCache(ttl=60) if use_cache else None
    results, elapsed = run_loop(SCRIPT, make_tools(backend, cache))
    return results, elapsed, backend, cache


res_a, t_a, be_a, _ = run(False)
res_b, t_b, be_b, cache = run(True)

print(f"запрошено вызовов инструментов: {REQUESTED}")
print(f"без кэша: выполнено {be_a.total()}, время цикла {t_a:.2f} с")
print(f"с кэшем:  выполнено {be_b.total()}, время цикла {t_b:.2f} с, {cache.stats()}")
print(f"ускорение цикла: {t_a / t_b:.2f}x")
equal = res_a == res_b
print(f"результаты инструментов совпадают: {equal}")

if not equal:
    sys.exit("ошибка: результаты с кэшем и без него различаются")
if be_a.total() != REQUESTED or be_b.total() != cache.misses or cache.hits + cache.misses != REQUESTED:
    sys.exit("ошибка: счётчики вызовов не сходятся")
if be_b.total() >= be_a.total():
    sys.exit("ошибка: кэш не уменьшил число выполнений")
print("итог: кэш убрал повторные вызовы, результаты те же")
