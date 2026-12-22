# langgraph==1.2.19, Python 3.12; собственный код автора: истечение TTL на управляемых часах и на реальном времени
import sys
import time

sys.dont_write_bytecode = True

from toolcache.cache import Backend, ToolCache  # noqa: E402


class FakeClock:
    # Управляемые часы, чтобы не ждать TTL по-настоящему
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


clock = FakeClock()
backend = Backend(delay=0)
# TTL на инструмент: погода живёт 30 с, поиск по документации 300 с, остальное 60 с
cache = ToolCache(ttl=60, ttl_by_tool={"get_weather": 30, "search_docs": 300}, clock=clock)


def weather():
    return cache.call("get_weather", backend.get_weather, {"city": "Москва"})


def search():
    return cache.call("search_docs", backend.search_docs, {"query": "kafka", "limit": 3})


def step(t, label, fn, expect):
    clock.now = t
    before = cache.misses
    fn()
    got = "miss" if cache.misses > before else "hit"
    print(f"t={t:>5.0f} с  {label:<12} {got}")
    if got != expect:
        sys.exit(f"ошибка: ожидали {expect}, получили {got} на t={t}")


step(0, "get_weather", weather, "miss")
step(0, "search_docs", search, "miss")
step(10, "get_weather", weather, "hit")
step(10, "search_docs", search, "hit")
step(31, "get_weather", weather, "miss")  # TTL 30 с истёк
step(31, "search_docs", search, "hit")
step(301, "search_docs", search, "miss")  # TTL 300 с истёк
print(f"счётчики: {cache.stats()}")
print(f"реальных выполнений: {dict(backend.counts)}")
if backend.counts["get_weather"] != 2 or backend.counts["search_docs"] != 2 or cache.expired != 2:
    sys.exit("ошибка: счётчики TTL не сходятся")

# Граничный случай: реальные часы, короткий TTL
real = ToolCache(ttl=0.3)
be2 = Backend(delay=0)
args = {"city": "Казань"}
real.call("get_weather", be2.get_weather, args)
real.call("get_weather", be2.get_weather, args)
time.sleep(0.4)
real.call("get_weather", be2.get_weather, args)
print(f"реальные часы, TTL 0.3 с, пауза 0.4 с: выполнений {be2.total()}, {real.stats()}")
if be2.total() != 2 or real.expired != 1:
    sys.exit("ошибка: запись не истекла по реальному времени")
print("итог: TTL работает по инструментам и по реальному времени")
