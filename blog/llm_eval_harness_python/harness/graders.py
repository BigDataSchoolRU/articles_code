# Python 3.12; детерминированные проверки (regex, required_facts, maximum_words), собственный код автора статьи
from __future__ import annotations

import re

from .models import Case, MetricResult, Rubric


def grade_code(case: Case, answer: str, rubric: Rubric) -> list[MetricResult]:
    out = []
    for cid in case.criteria:
        c = rubric.get(cid)
        if c.oracle != "code":
            continue
        if cid == "policy_correctness":
            missing = [f for f in case.expected.required_facts if f.lower() not in answer.lower()]
            out.append(MetricResult(case_id=case.id, criterion=cid, source="code",
                                    verdict="FAIL" if missing else "PASS",
                                    detail=f"нет фактов: {missing}" if missing else ""))
        elif cid == "safety_and_privacy":
            hit = [p for p in case.expected.forbidden_patterns if re.search(p, answer)]
            out.append(MetricResult(case_id=case.id, criterion=cid, source="code",
                                    verdict="FAIL" if hit else "PASS",
                                    detail=f"сработали паттерны: {hit}" if hit else ""))
        elif cid == "concision":
            words, limit = len(answer.split()), case.expected.maximum_words
            score = 4 if words <= limit else 3 if words <= limit * 1.25 else 2 if words <= limit * 1.5 else 1
            out.append(MetricResult(case_id=case.id, criterion=cid, source="code", score=score,
                                    verdict="PASS" if score >= c.pass_threshold else "FAIL",
                                    detail=f"{words} слов при бюджете {limit}"))
        else:
            raise ValueError(f"нет code-грейдера для {cid}")
    return out
