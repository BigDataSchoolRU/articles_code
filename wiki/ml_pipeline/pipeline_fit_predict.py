# scikit-learn==1.5.2, Python 3.10+; код по документации sklearn.pipeline.Pipeline (scikit-learn.org). Происхождение: проверено прогоном на стенде 2026-12-19.
"""Узкий смысл ML пайплайна: одна цепочка «преобразователь -> модель»
обучается одним fit и одинаково применяется при инференсе через predict."""
import sys

import numpy as np
import sklearn
from sklearn.datasets import load_wine
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


def human_size(n_bytes: int) -> str:
    """Размер в читаемых единицах с шагом 1024."""
    size = float(n_bytes)
    for unit in ("Б", "КБ", "МБ", "ГБ"):
        if size < 1024 or unit == "ГБ":
            return f"{size:.0f} {unit}" if unit == "Б" else f"{size:.2f} {unit}"
        size /= 1024
    return f"{size:.2f} ГБ"


print(f"Python {sys.version.split()[0]}, scikit-learn {sklearn.__version__}")

# 1. Данные: встроенный датасет wine, признаки в сильно разных масштабах
X, y = load_wine(return_X_y=True)
print(f"Датасет wine: {X.shape[0]} строк x {X.shape[1]} признаков, {human_size(X.nbytes)} в памяти")
print(f"Разброс масштабов признаков: min std = {X.std(axis=0).min():.3f}, max std = {X.std(axis=0).max():.1f}")

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.3, stratify=y, random_state=42
)

# 2. Сборка пайплайна: список именованных шагов, последний шаг это модель
pipe = Pipeline([
    ("scaler", StandardScaler()),
    ("model", LogisticRegression(max_iter=1000)),
])
print("\nШаги пайплайна:")
for name, step in pipe.steps:
    print(f"  {name}: {step.__class__.__name__}")

# 3. Один fit: scaler делает fit_transform на train, модель обучается на результате
pipe.fit(X_train, y_train)
scaler = pipe.named_steps["scaler"]
print("\nСредние, выученные scaler только на train (первые 3 признака):",
      np.round(scaler.mean_[:3], 3))

# 4. Инференс: predict прогоняет X_test через те же шаги (scaler.transform -> model.predict)
pred = pipe.predict(X_test)
acc_pipe = float((pred == y_test).mean())
print(f"\nТочность пайплайна на test: {acc_pipe:.3f}")

# 5. Проверка механизма: ручной прогон шагов даёт ровно те же предсказания
manual = pipe.named_steps["model"].predict(pipe[:-1].transform(X_test))
same = bool(np.array_equal(manual, pred))
print(f"Ручной transform + predict совпадает с pipe.predict: {same}")

# 6. Расхождение обучения и инференса: модель получила сырые данные без шага scaler
raw_pred = pipe.named_steps["model"].predict(X_test)
acc_raw = float((raw_pred == y_test).mean())
print(f"Та же модель на немасштабированных данных (забыли шаг препроцессинга): {acc_raw:.3f}")

if not same:
    print("ОШИБКА: пайплайн и ручная цепочка разошлись")
    sys.exit(1)
