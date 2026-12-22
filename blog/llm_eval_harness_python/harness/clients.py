# Python 3.12, pydantic==2.12.5, Ollama 0.40.22 (HTTP API /api/chat, /api/tags, /api/pull, /api/version); клиенты написаны автором статьи на stdlib urllib
from __future__ import annotations

import hashlib
import json
import time
import urllib.request
from pathlib import Path
from typing import Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)

MODEL = "qwen2.5:1.5b"


class ModelClient(Protocol):
    def generate_text(self, system: str, user: str) -> str: ...
    def generate_structured(self, system: str, user: str, schema: type[T]) -> T: ...


def _http(url: str, body: dict | None = None, timeout: int = 600) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"},
                                 method="POST" if body is not None else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def wait_ready(base: str, timeout: int = 180) -> str:
    """Ждёт ответа Ollama и возвращает версию сервера."""
    end = time.time() + timeout
    last = ""
    while time.time() < end:
        try:
            return _http(base + "/api/version", timeout=5)["version"]
        except Exception as e:  # noqa: BLE001
            last = str(e)
            time.sleep(2)
    raise RuntimeError(f"Ollama не отвечает по {base}: {last}")


def ensure_model(base: str, model: str = MODEL) -> int:
    """Скачивает модель при необходимости (нужна сеть) и возвращает размер в байтах."""
    def size() -> int | None:
        for m in _http(base + "/api/tags").get("models", []):
            if m["name"] == model:
                return m["size"]
        return None
    if size() is None:
        _http(base + "/api/pull", {"model": model, "stream": False}, timeout=3600)
    s = size()
    if s is None:
        raise RuntimeError(f"модель {model} не появилась после pull")
    return s


class OllamaClient:
    def __init__(self, base: str, model: str = MODEL):
        self.base, self.model = base, model

    def _chat(self, system: str, user: str, fmt: dict | None, num_predict: int) -> str:
        body = {
            "model": self.model, "stream": False,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            # temperature 0 и фиксированный seed: максимум повторяемости на живой модели
            "options": {"temperature": 0, "seed": 7, "num_predict": num_predict},
        }
        if fmt is not None:
            body["format"] = fmt  # structured output: JSON-схема в поле format
        return _http(self.base + "/api/chat", body)["message"]["content"].strip()

    def generate_text(self, system: str, user: str) -> str:
        return self._chat(system, user, None, 220)

    def generate_structured(self, system: str, user: str, schema: type[T]) -> T:
        return schema.model_validate_json(self._chat(system, user, schema.model_json_schema(), 200))


def key(kind: str, system: str, user: str, schema: str = "") -> str:
    return hashlib.sha256(json.dumps([kind, system, user, schema], ensure_ascii=False).encode()).hexdigest()


class RecordingClient:
    """Оборачивает живой клиент и пишет каждый ответ в JSONL."""
    def __init__(self, inner: ModelClient, path: Path):
        self.inner, self.path = inner, Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text("", encoding="utf-8")

    def _write(self, k: str, kind: str, out: str) -> None:
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"key": k, "kind": kind, "output": out}, ensure_ascii=False) + "\n")

    def generate_text(self, system: str, user: str) -> str:
        out = self.inner.generate_text(system, user)
        self._write(key("text", system, user), "text", out)
        return out

    def generate_structured(self, system: str, user: str, schema: type[T]) -> T:
        out = self.inner.generate_structured(system, user, schema)
        self._write(key("structured", system, user, schema.__name__), "structured", out.model_dump_json())
        return out


class ReplayClient:
    """Отдаёт записанные ответы по хэшу запроса, сеть не нужна."""
    def __init__(self, path: Path):
        self.store = {}
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                self.store[rec["key"]] = rec["output"]

    def _get(self, k: str) -> str:
        if k not in self.store:
            raise KeyError("в replay нет записи для этого запроса: промпт или кейс изменились, перезапишите ответы")
        return self.store[k]

    def generate_text(self, system: str, user: str) -> str:
        return self._get(key("text", system, user))

    def generate_structured(self, system: str, user: str, schema: type[T]) -> T:
        return schema.model_validate_json(self._get(key("structured", system, user, schema.__name__)))
