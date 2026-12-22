# Python 3.12, pydantic==2.12.5; модели контракта оценки, собственный код автора (по идее учебника Real Python, не копия)
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class StrictModel(BaseModel):
    # лишние поля запрещены: опечатка в JSON ловится при загрузке
    model_config = ConfigDict(extra="forbid")


class Criterion(StrictModel):
    id: str
    kind: Literal["categorical", "ordinal"]
    blocking: bool
    oracle: Literal["code", "llm_judge"]
    description: str
    anchors: dict[str, str] | None = None
    scale: tuple[int, int] | None = None
    pass_threshold: int | None = None

    @model_validator(mode="after")
    def check_kind(self):
        if self.kind == "categorical":
            if self.anchors is None or set(self.anchors) != {"PASS", "FAIL", "REVIEW"}:
                raise ValueError("категориальному критерию нужны ровно три якоря PASS, FAIL, REVIEW")
            if self.scale is not None or self.pass_threshold is not None:
                raise ValueError("у категориального критерия нет scale и pass_threshold")
        else:
            if self.scale is None or self.pass_threshold is None or self.anchors:
                raise ValueError("порядковому критерию нужны scale и pass_threshold, без anchors")
            if not self.scale[0] <= self.pass_threshold <= self.scale[1]:
                raise ValueError("pass_threshold вне шкалы")
        return self


class Rubric(StrictModel):
    origin: str
    criteria: list[Criterion]

    @model_validator(mode="after")
    def unique_ids(self):
        ids = [c.id for c in self.criteria]
        if len(ids) != len(set(ids)):
            raise ValueError("id критериев повторяются")
        return self

    def get(self, cid: str) -> Criterion:
        return next(c for c in self.criteria if c.id == cid)


class Expected(StrictModel):
    decision: Literal["approve", "deny", "escalate"]
    required_facts: list[str]
    forbidden_patterns: list[str]
    maximum_words: int = Field(gt=0)

    @field_validator("forbidden_patterns")
    @classmethod
    def validate_patterns(cls, v: list[str]) -> list[str]:
        for p in v:
            try:
                re.compile(p)  # невалидный regex падает при загрузке, а не посреди прогона
            except re.error as e:
                # re.error не наследует ValueError: без обёртки pydantic не превратит его в ValidationError
                raise ValueError(f"невалидный regex {p!r}: {e}") from None
        return v


class Case(StrictModel):
    id: str
    user_message: str
    policy: str
    expected: Expected
    criteria: list[str]
    tags: list[str]
    critical: bool
    split: Literal["dev", "release", "regression"]


class Judgment(StrictModel):
    """Что заявил судья. Решение принимает харнесс, а не судья."""
    verdict: Literal["PASS", "FAIL", "REVIEW"]
    score: int = Field(ge=1, le=4)
    rationale: str


class MetricResult(StrictModel):
    """Что решил харнесс."""
    case_id: str
    criterion: str
    verdict: Literal["PASS", "FAIL", "REVIEW"]
    source: Literal["code", "llm_judge"]
    score: int | None = None
    detail: str = ""


def load_rubric(path: Path) -> Rubric:
    return Rubric.model_validate(json.loads(Path(path).read_text(encoding="utf-8")))


def load_cases(path: Path, rubric: Rubric) -> list[Case]:
    """JSON Lines: один объект на строку."""
    ids = {c.id for c in rubric.criteria}
    cases = []
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        case = Case.model_validate_json(line)
        unknown = set(case.criteria) - ids
        if unknown:
            raise ValueError(f"строка {n}: неизвестные критерии {sorted(unknown)}")
        cases.append(case)
    return cases
