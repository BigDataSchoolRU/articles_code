# pydantic==2.14.4, sqlite3 из stdlib; собственная реализация пяти guardrails (текст повода TDS не читали, код не копия)
"""Пять ограничений ущерба для tool-вызовов AI-агента.

1. Валидация аргументов: Pydantic, extra=forbid, ограничения Field.
2. Allowlist: единственная точка вызова dispatch_tool.
3. Read-only SQLite: URI file:...?mode=ro с uri=True (флаг SQLITE_OPEN_URI).
4. Лимит шагов цикла агента: MAX_STEPS.
5. Запись вне цикла: confirmation_required, UUID-ключ от приложения, INSERT OR IGNORE.
"""
import json
import sqlite3
import uuid
from pathlib import Path
from typing import Any, Callable

from pydantic import BaseModel, ConfigDict, Field, ValidationError

MAX_STEPS = 8
MAX_TOOL_RESULT_CHARS = 4000


# --- 1. Модели аргументов: лишнее поле = ошибка, границы явные ---
class StrictArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class GetOrderArgs(StrictArgs):
    order_id: int = Field(ge=1, le=10_000_000)


class FindCustomersArgs(StrictArgs):
    name: str = Field(min_length=2, max_length=80)


class RefundArgs(StrictArgs):
    order_id: int = Field(ge=1, le=10_000_000)
    reason: str = Field(min_length=5, max_length=300)


# --- Синтетическая БД ---
def create_demo_db(path: str | Path, customers: int = 500) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE customers(id INTEGER PRIMARY KEY, name TEXT NOT NULL);
        CREATE TABLE orders(id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL,
                            amount REAL NOT NULL, status TEXT NOT NULL);
        CREATE TABLE refunds(id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER NOT NULL,
                             reason TEXT NOT NULL, idem_key TEXT NOT NULL UNIQUE);
        """
    )
    conn.executemany(
        "INSERT INTO customers(id, name) VALUES (?, ?)",
        [(i, f"Customer Ivanov {i:04d}") for i in range(1, customers + 1)],
    )
    conn.executemany(
        "INSERT INTO orders(id, customer_id, amount, status) VALUES (?, ?, ?, ?)",
        [(i, (i % customers) + 1, round(100 + i * 1.5, 2), "paid") for i in range(1, customers * 2 + 1)],
    )
    conn.commit()
    conn.close()
    return path


# --- 3. Read-only подключение через URI ---
def open_readonly(path: str | Path) -> sqlite3.Connection:
    # uri=True включает SQLITE_OPEN_URI, иначе mode=ro трактуется как часть имени файла
    return sqlite3.connect(f"file:{Path(path).as_posix()}?mode=ro", uri=True)


# --- Инструменты (только чтение, параметризованный SQL) ---
def get_order(conn: sqlite3.Connection, args: GetOrderArgs) -> Any:
    row = conn.execute(
        "SELECT id, customer_id, amount, status FROM orders WHERE id = ?", (args.order_id,)
    ).fetchone()
    if row is None:
        return {"found": False, "order_id": args.order_id}
    return {"found": True, "id": row[0], "customer_id": row[1], "amount": row[2], "status": row[3]}


def find_customers(conn: sqlite3.Connection, args: FindCustomersArgs) -> Any:
    rows = conn.execute(
        "SELECT id, name FROM customers WHERE name LIKE ? ORDER BY id", (f"%{args.name}%",)
    ).fetchall()
    return [{"id": r[0], "name": r[1]} for r in rows]


# --- 2. Allowlist: имя -> (функция, модель аргументов). Записи здесь нет ---
TOOLS: dict[str, tuple[Callable[..., Any], type[StrictArgs]]] = {
    "get_order": (get_order, GetOrderArgs),
    "find_customers": (find_customers, FindCustomersArgs),
}


def _dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, default=str)


def truncate_chars(text: str, limit: int = MAX_TOOL_RESULT_CHARS) -> str:
    """Наивная обрезка по символам: может оборвать JSON посреди структуры."""
    return text[:limit]


def truncate_structured(result: Any, limit: int = MAX_TOOL_RESULT_CHARS) -> str:
    """Структурная обрезка: режем элементы списка, JSON остаётся валидным."""
    text = _dumps({"result": result, "truncated": False})
    if len(text) <= limit:
        return text
    if isinstance(result, list):
        total = len(result)
        lo, hi = 0, total
        # бинарный поиск максимального числа элементов, которое влезает в лимит
        while lo < hi:
            mid = (lo + hi + 1) // 2
            cand = _dumps({"result": result[:mid], "truncated": True, "returned": mid, "total": total})
            if len(cand) <= limit:
                lo = mid
            else:
                hi = mid - 1
        return _dumps({"result": result[:lo], "truncated": True, "returned": lo, "total": total})
    return _dumps({"error": "result_too_large", "chars": len(text)})


def dispatch_tool(conn: sqlite3.Connection, name: str, raw_args: Any,
                  limit: int = MAX_TOOL_RESULT_CHARS) -> str:
    """Единственная точка вызова инструмента. Ошибки возвращаются модели как данные."""
    if name not in TOOLS:
        return _dumps({"error": "unknown_tool", "tool": name, "allowed": sorted(TOOLS)})
    fn, model = TOOLS[name]
    try:
        args = model.model_validate(raw_args)
    except ValidationError as e:
        details = [{"type": d["type"], "loc": list(d["loc"]), "msg": d["msg"]} for d in e.errors()]
        return _dumps({"error": "invalid_arguments", "tool": name, "details": details})
    try:
        result = fn(conn, args)
    except sqlite3.Error as e:
        return _dumps({"error": "db_error", "type": type(e).__name__, "msg": str(e)})
    return truncate_structured(result, limit)


# --- 4. Цикл агента с лимитом шагов; model_step подставной вместо LLM ---
def run_agent_loop(conn: sqlite3.Connection, model_step: Callable[[list], dict],
                   max_steps: int = MAX_STEPS) -> dict:
    history: list[dict] = []
    for step in range(1, max_steps + 1):
        call = model_step(history)
        if "final" in call:
            return {"status": "done", "steps": step, "answer": call["final"], "history": history}
        out = dispatch_tool(conn, call.get("tool", ""), call.get("args", {}))
        history.append({"step": step, "tool": call.get("tool"), "result": out})
    return {"status": "step_limit", "steps": max_steps, "history": history}


# --- 5. Запись вне автономного цикла ---
def request_refund(db_path: str | Path, order_id: int, reason: str,
                   confirmed: bool = False, idempotency_key: str | None = None) -> dict:
    args = RefundArgs(order_id=order_id, reason=reason)
    if not confirmed:
        # ключ генерирует приложение, а не модель
        return {"status": "confirmation_required", "order_id": args.order_id,
                "reason": args.reason, "idempotency_key": str(uuid.uuid4())}
    if not idempotency_key:
        return {"status": "error", "error": "idempotency_key_required"}
    conn = sqlite3.connect(db_path)
    try:
        cur = conn.execute(
            "INSERT OR IGNORE INTO refunds(order_id, reason, idem_key) VALUES (?, ?, ?)",
            (args.order_id, args.reason, idempotency_key),
        )
        conn.commit()
        return {"status": "created" if cur.rowcount == 1 else "duplicate_ignored",
                "idempotency_key": idempotency_key}
    finally:
        conn.close()


def human_size(n: int) -> str:
    for unit in ("байт", "КБ", "МБ", "ГБ"):
        if n < 1024 or unit == "ГБ":
            return f"{n} {unit}" if unit == "байт" else f"{n:.2f} {unit}"
        n /= 1024
    return str(n)
