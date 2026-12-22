# langgraph==1.2.19, Python 3.12; собственный код автора: граничные случаи построения ключа кэша
import sys

sys.dont_write_bytecode = True

from toolcache.cache import ToolCache  # noqa: E402

k = ToolCache.make_key

same_a = k("search_docs", {"query": "kafka", "limit": 3})
same_b = k("search_docs", {"limit": 3, "query": "kafka"})
print(f"порядок аргументов:  {same_a}")
print(f"                     {same_b}")
print(f"ключи равны: {same_a == same_b}")
if same_a != same_b:
    sys.exit("ошибка: порядок аргументов повлиял на ключ")

variants = {
    "int 3": k("search_docs", {"limit": 3}),
    "float 3.0": k("search_docs", {"limit": 3.0}),
    "str '3'": k("search_docs", {"limit": "3"}),
    "bool True": k("search_docs", {"limit": True}),
}
for label, key in variants.items():
    print(f"{label:<10} -> {key}")
if len(set(variants.values())) != len(variants):
    sys.exit("ошибка: ожидали четыре разных ключа для разных типов")
print("разные типы дают разные ключи: приводите типы схемой аргументов до ключа")

print(f"кириллица без экранирования: {k('get_weather', {'city': 'Москва'})}")

# Аргумент, который нельзя сериализовать, обходит кэш
cache = ToolCache(ttl=60)
calls = []


def fn(tags):
    calls.append(1)
    return "ok"


cache.call("tagger", fn, {"tags": {"a", "b"}})
cache.call("tagger", fn, {"tags": {"a", "b"}})
print(f"set в аргументах: выполнений {len(calls)}, {cache.stats()}")
if len(calls) != 2 or cache.bypass != 2:
    sys.exit("ошибка: несериализуемые аргументы должны обходить кэш")
print("итог: ключ нормализован по порядку, несериализуемые аргументы не кэшируются")
