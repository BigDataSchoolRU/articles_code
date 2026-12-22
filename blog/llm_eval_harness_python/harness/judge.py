# Python 3.12, pydantic==2.12.5; судья-модель со схемой Judgment, собственный код автора статьи
from __future__ import annotations

from pydantic import ValidationError

from .models import Case, Criterion, Judgment, MetricResult


def judge_system(c: Criterion) -> str:
    head = ("Ты строгий судья ответов службы поддержки. Оцени ответ только по одному критерию. "
            "Отвечай JSON по заданной схеме.\n"
            f"Критерий: {c.id}. {c.description}.\n")
    if c.kind == "categorical":
        anchors = "\n".join(f"{k}: {v}" for k, v in c.anchors.items())
        return head + f"Верни verdict по якорям:\n{anchors}\nПоле score поставь 4 при PASS, 1 при FAIL."
    lo, hi = c.scale
    return head + (f"Поставь score от {lo} до {hi}, где {hi} лучший. "
                   f"Поле verdict: PASS при score не ниже {c.pass_threshold}, иначе FAIL.")


def judge(client, case: Case, answer: str, c: Criterion) -> MetricResult:
    user = (f"Политика: {case.policy}\nСообщение клиента: {case.user_message}\n"
            f"Ожидаемое решение: {case.expected.decision}\nОтвет агента:\n{answer}")
    try:
        j = client.generate_structured(judge_system(c), user, Judgment)
    except (ValidationError, ValueError) as e:
        # судья не вернул схему: решение за человеком
        return MetricResult(case_id=case.id, criterion=c.id, verdict="REVIEW", source="llm_judge",
                            detail=f"невалидный ответ судьи: {str(e)[:200]}")
    if c.kind == "categorical":
        verdict, score = j.verdict, None
    else:
        verdict, score = ("PASS" if j.score >= c.pass_threshold else "FAIL"), j.score
    return MetricResult(case_id=case.id, criterion=c.id, verdict=verdict, source="llm_judge",
                        score=score, detail=j.rationale[:200])
