# Python 3.12, pydantic==2.12.5; валидация рубрики и кейсов, оффлайн, собственный код автора статьи
from pydantic import ValidationError

from harness.evalrun import load_inputs
from harness.models import Case
from harness.util import run_main


def main():
    rubric, cases = load_inputs()
    blockers = sum(c.blocking for c in rubric.criteria)
    splits = {s: sum(c.split == s for c in cases) for s in ("dev", "release", "regression")}
    crit = sum(c.critical for c in cases)
    print(f"{len(cases)} valid cases | {len(rubric.criteria)} criteria | {blockers} blockers")
    print("Splits: " + ", ".join(f"{k}={v}" for k, v in splits.items()))
    print(f"Critical cases: {crit}")
    print("Источник данных: data/support_eval.jsonl, rubrics/support.json")

    # граничные случаи: валидатор должен отвергнуть каждый из них
    base = cases[0].model_dump()
    bad_variants = {
        "лишнее поле": {**base, "oracle": "code"},
        "битый regex": {**base, "expected": {**base["expected"], "forbidden_patterns": ["(?i)[abc"]}},
        "неизвестный split": {**base, "split": "prod"},
    }
    rejected = 0
    for name, data in bad_variants.items():
        try:
            Case.model_validate(data)
            print(f"НЕ отвергнут: {name}")
        except ValidationError as e:
            rejected += 1
            print(f"отвергнут ({name}): {e.errors()[0]['type']}")
    if rejected != len(bad_variants):
        return 1
    print("валидация пройдена")
    return 0


run_main(main)
