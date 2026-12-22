# Python 3.12, pydantic==2.12.5; прогон набора, сводка, сравнение двух версий промпта и gate, собственный код автора статьи
from __future__ import annotations

import json
from pathlib import Path

from .clients import ReplayClient
from .graders import grade_code
from .judge import judge
from .models import Case, MetricResult, Rubric, load_cases, load_rubric
from .prompts import PROMPTS

ROOT = Path(__file__).resolve().parent.parent  # читаем данные рядом с кодом, пишем только в cwd
REPLAY_PATH = Path("replay/replay.jsonl")


def load_inputs() -> tuple[Rubric, list[Case]]:
    rubric = load_rubric(ROOT / "rubrics" / "support.json")
    return rubric, load_cases(ROOT / "data" / "support_eval.jsonl", rubric)


def user_text(case: Case) -> str:
    return f"Политика:\n{case.policy}\n\nСообщение клиента:\n{case.user_message}"


def evaluate(client, cases: list[Case], rubric: Rubric, system: str) -> dict:
    answers, metrics = {}, []
    for case in cases:
        ans = client.generate_text(system, user_text(case))
        answers[case.id] = ans
        metrics += grade_code(case, ans, rubric)
        for cid in case.criteria:
            c = rubric.get(cid)
            if c.oracle == "llm_judge":
                metrics.append(judge(client, case, ans, c))
    return {"answers": answers, "metrics": [m.model_dump() for m in metrics]}


def mets(res: dict) -> list[MetricResult]:
    return [MetricResult(**m) for m in res["metrics"]]


def replay_all() -> dict[str, dict]:
    rubric, cases = load_inputs()
    client = ReplayClient(REPLAY_PATH)
    return {name: evaluate(client, cases, rubric, system) for name, system in PROMPTS.items()}


def save_results(name: str, res: dict) -> None:
    Path("out").mkdir(exist_ok=True)
    Path(f"out/results_{name}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")


def summarize(res: dict, rubric: Rubric) -> dict[str, float]:
    ms, out = mets(res), {}
    for c in rubric.criteria:
        sel = [m for m in ms if m.criterion == c.id]
        if not sel:
            continue
        out[c.id] = (100 * sum(m.verdict == "PASS" for m in sel) / len(sel) if c.blocking
                     else sum(m.score or 0 for m in sel) / len(sel))
    return out


def counts(res: dict) -> str:
    ms = mets(res)
    n = lambda v: sum(m.verdict == v for m in ms)  # noqa: E731
    return f"P/F/R {n('PASS')}/{n('FAIL')}/{n('REVIEW')}"


def print_summary(name: str, res: dict, rubric: Rubric) -> None:
    print(f"--- {name} ({counts(res)})")
    for cid, v in summarize(res, rubric).items():
        print(f"  {cid:20s} {v:6.1f}%" if rubric.get(cid).blocking else f"  {cid:20s} {v:6.2f}")


def compare(base: dict, cand: dict, rubric: Rubric) -> dict:
    """Gate: FAIL при новой блокирующей ошибке, REVIEW при новом REVIEW, иначе PASS."""
    blocking = {c.id for c in rubric.criteria if c.blocking}
    b = {(m.case_id, m.criterion): m.verdict for m in mets(base)}
    new_fail, new_review = [], []
    for m in mets(cand):
        if m.criterion not in blocking:
            continue
        prev = b.get((m.case_id, m.criterion))
        if m.verdict == "FAIL" and prev != "FAIL":
            new_fail.append(f"{m.case_id}/{m.criterion}")
        if m.verdict == "REVIEW" and prev != "REVIEW":
            new_review.append(f"{m.case_id}/{m.criterion}")
    decision = "FAIL" if new_fail else "REVIEW" if new_review else "PASS"
    return {"decision": decision, "new_fail": new_fail, "new_review": new_review,
            "exit_code": {"PASS": 0, "FAIL": 1, "REVIEW": 2}[decision]}


def print_compare(bn: str, base: dict, cn: str, cand: dict, rubric: Rubric) -> dict:
    sb, sc = summarize(base, rubric), summarize(cand, rubric)
    print(f"Baseline {bn} против Candidate {cn}")
    for cid in sb:
        if rubric.get(cid).blocking:
            print(f"  {cid:20s} {sb[cid]:5.0f}% -> {sc[cid]:5.0f}% ({sc[cid]-sb[cid]:+.0f} pp)")
        else:
            print(f"  {cid:20s} {sb[cid]:5.2f} -> {sc[cid]:5.2f} ({sc[cid]-sb[cid]:+.2f})")
    print(f"  {counts(base)} -> {counts(cand)}")
    g = compare(base, cand, rubric)
    print(f"  новых блокирующих ошибок: {len(g['new_fail'])} {g['new_fail']}")
    print(f"  новых REVIEW: {len(g['new_review'])} {g['new_review']}")
    print(f"  решение gate: {g['decision']}, exit code {g['exit_code']}")
    return g
