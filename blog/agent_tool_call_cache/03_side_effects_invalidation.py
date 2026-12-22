# langgraph==1.2.19, Python 3.12; собственный код автора: инструмент с побочным эффектом, устаревшие данные и инвалидация по имени
import sys

sys.dont_write_bytecode = True

from toolcache.cache import Backend, ToolCache, make_tools, run_loop  # noqa: E402

SCRIPT = [
    [("get_balance", {"account": "A"})],
    [("transfer", {"src": "A", "dst": "B", "amount": 30})],
    [("get_balance", {"account": "A"})],
]


def run(use_cache, invalidate):
    backend = Backend(delay=0.05)
    cache = ToolCache(ttl=600) if use_cache else None
    results, _ = run_loop(SCRIPT, make_tools(backend, cache, invalidate_on_write=invalidate))
    return results, backend, cache


truth, be0, _ = run(False, False)
stale, be1, c1 = run(True, False)
fresh, be2, c2 = run(True, True)

print(f"эталон без кэша:            {truth}")
print(f"кэш без инвалидации:        {stale}  ({c1.stats()})")
print(f"кэш с инвалидацией по имени: {fresh}  ({c2.stats()})")

if stale == truth:
    sys.exit("ошибка: ожидали устаревший баланс без инвалидации")
if fresh != truth:
    sys.exit("ошибка: с инвалидацией результаты должны совпасть с эталоном")
if c2.invalidated != 1:
    sys.exit("ошибка: ожидали одну инвалидированную запись")
print("итог: без инвалидации второй get_balance вернул старое значение, с инвалидацией значение свежее")
