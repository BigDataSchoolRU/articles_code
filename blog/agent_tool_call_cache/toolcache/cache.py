# langgraph==1.2.19, Python 3.12; собственный код автора статьи (кэш не из документации вендора), цикл по схеме ToolNode из документации LangGraph
import json
import os
import threading
import time
from collections import Counter

os.environ.setdefault("NO_COLOR", "1")

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage  # noqa: E402
from langchain_core.tools import tool  # noqa: E402
from langgraph.graph import START, MessagesState, StateGraph  # noqa: E402
from langgraph.prebuilt import ToolNode, tools_condition  # noqa: E402


class ToolCache:
    """Мемоизация результатов инструментов: ключ = имя + нормализованные аргументы, TTL, счётчики."""

    def __init__(self, ttl=60.0, ttl_by_tool=None, clock=time.monotonic, single_flight=True):
        self.ttl = ttl
        self.ttl_by_tool = ttl_by_tool or {}
        self._clock = clock
        self.single_flight = single_flight
        self._store = {}
        self._key_locks = {}
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0
        self.expired = 0
        self.invalidated = 0
        self.bypass = 0

    @staticmethod
    def make_key(name, args):
        # sort_keys убирает зависимость от порядка аргументов; TypeError для несериализуемых значений
        return name + ":" + json.dumps(args, sort_keys=True, ensure_ascii=False, separators=(",", ":"))

    def _lookup(self, key):
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return False, None
            value, expires = entry
            if self._clock() >= expires:
                del self._store[key]
                self.expired += 1
                return False, None
            return True, value

    def _hit(self):
        with self._lock:
            self.hits += 1

    def _compute(self, key, name, fn, args):
        value = fn(**args)
        ttl = self.ttl_by_tool.get(name, self.ttl)
        with self._lock:
            self._store[key] = (value, self._clock() + ttl)
            self.misses += 1
        return value

    def call(self, name, fn, args):
        try:
            key = self.make_key(name, args)
        except TypeError:
            # ключ построить нельзя: выполняем без кэша
            with self._lock:
                self.bypass += 1
            return fn(**args)
        found, value = self._lookup(key)
        if found:
            self._hit()
            return value
        if not self.single_flight:
            return self._compute(key, name, fn, args)
        # single-flight: параллельные одинаковые вызовы ждут первый
        with self._lock:
            klock = self._key_locks.setdefault(key, threading.Lock())
        with klock:
            found, value = self._lookup(key)
            if found:
                self._hit()
                return value
            return self._compute(key, name, fn, args)

    def invalidate(self, name):
        prefix = name + ":"
        with self._lock:
            keys = [k for k in self._store if k.startswith(prefix)]
            for k in keys:
                del self._store[k]
            self.invalidated += len(keys)
        return len(keys)

    @property
    def hit_rate(self):
        total = self.hits + self.misses
        return self.hits / total if total else 0.0

    def stats(self):
        return (f"hits={self.hits} misses={self.misses} expired={self.expired} "
                f"invalidated={self.invalidated} bypass={self.bypass} hit_rate={self.hit_rate:.1%}")


class Backend:
    """Чистые инструменты с искусственной задержкой и счётчиком реальных выполнений."""

    def __init__(self, delay=0.2):
        self.delay = delay
        self.counts = Counter()
        self._lock = threading.Lock()
        self.accounts = {"A": 100, "B": 50}

    def _count(self, name):
        with self._lock:
            self.counts[name] += 1

    def total(self):
        return sum(self.counts.values())

    def get_weather(self, city):
        self._count("get_weather")
        time.sleep(self.delay)
        return f"{city}: {sum(map(ord, city)) % 15 + 5} C"

    def search_docs(self, query, limit=3):
        self._count("search_docs")
        time.sleep(self.delay)
        return "; ".join(f"{query}#{i}" for i in range(limit))

    def get_balance(self, account):
        self._count("get_balance")
        time.sleep(self.delay)
        return f"{account}={self.accounts[account]}"

    def transfer(self, src, dst, amount):
        self._count("transfer")
        time.sleep(self.delay)
        self.accounts[src] -= amount
        self.accounts[dst] += amount
        return f"ok: {src}->{dst} {amount}"


def make_tools(backend, cache, invalidate_on_write=True):
    """Инструменты LangChain. Кэш стоит внутри исполнителя, то есть между tool_calls и реальным вызовом."""

    def run(name, fn, args):
        return cache.call(name, fn, args) if cache else fn(**args)

    @tool
    def get_weather(city: str) -> str:
        """Погода в городе."""
        return run("get_weather", backend.get_weather, {"city": city})

    @tool
    def search_docs(query: str, limit: int = 3) -> str:
        """Поиск по документации."""
        return run("search_docs", backend.search_docs, {"query": query, "limit": limit})

    @tool
    def get_balance(account: str) -> str:
        """Баланс счёта."""
        return run("get_balance", backend.get_balance, {"account": account})

    @tool
    def transfer(src: str, dst: str, amount: int) -> str:
        """Перевод между счетами (побочный эффект, не кэшируется)."""
        result = backend.transfer(src, dst, amount)
        if cache and invalidate_on_write:
            cache.invalidate("get_balance")
        return result

    return [get_weather, search_docs, get_balance, transfer]


def _model_node(script):
    # Заглушка LLM по сценарию: на шаге n отдаёт заранее заданные tool_calls
    def node(state):
        n = sum(isinstance(m, AIMessage) for m in state["messages"])
        if n < len(script):
            calls = [{"name": nm, "args": a, "id": f"call_{n}_{i}", "type": "tool_call"}
                     for i, (nm, a) in enumerate(script[n])]
            return {"messages": [AIMessage(content="", tool_calls=calls)]}
        return {"messages": [AIMessage(content="Готово")]}

    return node


def run_loop(script, tools):
    """Агентный цикл на ToolNode. Возвращает (содержимое tool-сообщений, время цикла в секундах)."""
    g = StateGraph(MessagesState)
    g.add_node("model", _model_node(script))
    g.add_node("tools", ToolNode(tools))
    g.add_edge(START, "model")
    g.add_conditional_edges("model", tools_condition)
    g.add_edge("tools", "model")
    app = g.compile()
    t0 = time.perf_counter()
    out = app.invoke({"messages": [HumanMessage("выполни план")]}, {"recursion_limit": 50})
    elapsed = time.perf_counter() - t0
    results = [m.content for m in out["messages"] if isinstance(m, ToolMessage)]
    return results, elapsed
