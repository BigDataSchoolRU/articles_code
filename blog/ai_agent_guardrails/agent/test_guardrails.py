# pytest==8.3.4, pydantic==2.14.4; собственные тесты пяти guardrails без LLM, подставной tool_call
import json
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from agent import guardrails as g  # noqa: E402


@pytest.fixture
def db(tmp_path):
    return g.create_demo_db(tmp_path / "shop.db")


@pytest.fixture
def ro(db):
    conn = g.open_readonly(db)
    yield conn
    conn.close()


def test_unknown_tool_is_error(ro):
    out = json.loads(g.dispatch_tool(ro, "drop_table", {}))
    assert out["error"] == "unknown_tool"


def test_extra_field_is_validation_error(ro):
    out = json.loads(g.dispatch_tool(ro, "get_order", {"order_id": 1, "sql": "DELETE"}))
    assert out["error"] == "invalid_arguments"
    assert out["details"][0]["type"] == "extra_forbidden"


def test_out_of_range_is_validation_error(ro):
    out = json.loads(g.dispatch_tool(ro, "get_order", {"order_id": 0}))
    assert out["details"][0]["type"] == "greater_than_equal"


def test_valid_call(ro):
    out = json.loads(g.dispatch_tool(ro, "get_order", {"order_id": 5}))
    assert out["result"]["found"] is True


def test_write_through_readonly_fails(ro):
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        ro.execute("DELETE FROM orders")


def test_write_without_confirmation(db):
    out = g.request_refund(db, 5, "broken item")
    assert out["status"] == "confirmation_required"
    assert len(out["idempotency_key"]) == 36


def test_retry_same_key_no_duplicate(db):
    key = g.request_refund(db, 5, "broken item")["idempotency_key"]
    first = g.request_refund(db, 5, "broken item", confirmed=True, idempotency_key=key)
    second = g.request_refund(db, 5, "broken item", confirmed=True, idempotency_key=key)
    assert first["status"] == "created"
    assert second["status"] == "duplicate_ignored"
    conn = sqlite3.connect(db)
    assert conn.execute("SELECT COUNT(*) FROM refunds").fetchone()[0] == 1
    conn.close()


def test_loop_stops_at_step_limit(ro):
    calls = []

    def looping_model(history):
        calls.append(1)
        return {"tool": "get_order", "args": {"order_id": 1}}

    out = g.run_agent_loop(ro, looping_model)
    assert out["status"] == "step_limit"
    assert len(calls) == g.MAX_STEPS


def test_char_truncation_breaks_json_structural_does_not(ro):
    result = g.find_customers(ro, g.FindCustomersArgs(name="Ivanov"))
    raw = json.dumps({"result": result}, ensure_ascii=False)
    assert len(raw) > g.MAX_TOOL_RESULT_CHARS
    with pytest.raises(json.JSONDecodeError):
        json.loads(g.truncate_chars(raw))
    ok = g.truncate_structured(result)
    assert len(ok) <= g.MAX_TOOL_RESULT_CHARS
    assert json.loads(ok)["truncated"] is True
