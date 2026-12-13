# python 3.12, pandas 2.2.3, numpy 2.1.3; иллюстрация механизма baseline/constraints/violations, НЕ реализация SageMaker Model Monitor или Vertex AI; на стенде ещё не прогонялось
"""Мини-модель мониторинга: baseline по обучающим данным, отчёт о нарушениях на живой выборке,
метрика качества по ground truth. Пороги и правила выбраны для примера, облачные сервисы
по умолчанию работают иначе."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent
rng = np.random.default_rng(42)


def make_data(n, shift=0.0, null_share=0.0, new_cat=False):
    # Синтетика: два числовых признака, один категориальный, бинарная метка
    age = rng.normal(40 + shift * 10, 10, n)
    income = rng.lognormal(10 + shift * 0.3, 0.4, n)
    cats = ["web", "app"] + (["partner"] if new_cat else [])
    channel = rng.choice(cats, n)
    label = ((age > 45) ^ (rng.random(n) < 0.1)).astype(int)
    df = pd.DataFrame({"age": age, "income": income, "channel": channel, "label": label})
    if null_share:
        df.loc[df.sample(frac=null_share, random_state=1).index, "income"] = np.nan
    return df


def predict(df):
    # «Модель», обученная на baseline: простое правило по возрасту
    return (df["age"] > 45).astype(int)


# 1. Baseline: статистики и ограничения по каждому признаку обучающих данных
def build_baseline(df, features):
    stats, constraints = {}, {}
    for col in features:
        s = df[col]
        if pd.api.types.is_numeric_dtype(s):
            q = s.quantile([0.01, 0.5, 0.99])
            stats[col] = {"mean": float(s.mean()), "std": float(s.std()), "p50": float(q[0.5])}
            constraints[col] = {"type": "numeric", "completeness": float(s.notna().mean()),
                                "min": float(q[0.01]), "max": float(q[0.99]),
                                "mean": float(s.mean()), "std": float(s.std())}
        else:
            dist = s.value_counts(normalize=True).to_dict()
            stats[col] = {"distribution": {k: float(v) for k, v in dist.items()}}
            constraints[col] = {"type": "categorical", "completeness": float(s.notna().mean()),
                                "domain": sorted(dist)}
    return {"statistics": stats, "constraints": constraints}


# 2. Сравнение живой выборки с ограничениями baseline -> список нарушений
def check(live, baseline, out_of_range_tol=0.05, mean_shift_sigma=0.5):
    violations = []
    for col, c in baseline["constraints"].items():
        s = live[col]
        compl = float(s.notna().mean())
        if compl < c["completeness"] - 0.01:
            violations.append({"feature": col, "check": "completeness",
                               "detail": f"{compl:.3f} < baseline {c['completeness']:.3f}"})
        if c["type"] == "numeric":
            share = float(((s < c["min"]) | (s > c["max"])).mean())
            if share > out_of_range_tol:
                violations.append({"feature": col, "check": "out_of_range",
                                   "detail": f"{share:.1%} значений вне [p1, p99] baseline"})
            shift = abs(float(s.mean()) - c["mean"]) / c["std"]
            if shift > mean_shift_sigma:
                violations.append({"feature": col, "check": "mean_shift",
                                   "detail": f"сдвиг среднего {shift:.2f} sigma"})
        else:
            unknown = sorted(set(s.dropna()) - set(c["domain"]))
            if unknown:
                violations.append({"feature": col, "check": "unknown_category",
                                   "detail": f"новые значения: {unknown}"})
    return violations


FEATURES = ["age", "income", "channel"]
train = make_data(5000)
baseline = build_baseline(train, FEATURES)
(OUT / "baseline.json").write_text(json.dumps(baseline, ensure_ascii=False, indent=2))
print("baseline сохранён:", sorted(baseline["constraints"]))

# 3. «Захваченный» трафик: чистый и сдвинутый (дрейф, пропуски, новая категория)
for name, live in [("clean", make_data(1000)),
                   ("drifted", make_data(1000, shift=1.0, null_share=0.1, new_cat=True))]:
    report = {"window": name, "violations": check(live, baseline)}
    # 4. Качество модели: появляется только когда пришли метки ground truth
    report["accuracy"] = round(float((predict(live) == live["label"]).mean()), 3)
    (OUT / f"violations_{name}.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"[{name}] нарушений: {len(report['violations'])}, accuracy={report['accuracy']}")
    for v in report["violations"]:
        print("  ALERT", v["feature"], v["check"], "-", v["detail"])
