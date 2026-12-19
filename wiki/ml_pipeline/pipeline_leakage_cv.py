# scikit-learn==1.5.2, Python 3.10+; код по руководству scikit-learn (Common pitfalls, data leakage). Происхождение: проверено прогоном на стенде 2026-12-19.
"""Утечка данных: препроцессинг, обученный на всём датасете до кросс-валидации,
видит валидационные фолды. Внутри Pipeline он переобучается на каждом фолде заново."""
import sys

import numpy as np
import sklearn
from sklearn.datasets import load_wine
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score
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
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=0)

# Часть 1. Масштабирование вне и внутри пайплайна на wine
X, y = load_wine(return_X_y=True)

# Вне пайплайна: scaler видел средние и дисперсии всех строк, включая будущие валидационные фолды
X_scaled_all = StandardScaler().fit_transform(X)
score_out = cross_val_score(LogisticRegression(max_iter=1000), X_scaled_all, y, cv=cv)

# Внутри пайплайна: на каждом фолде scaler обучается только на train-части
pipe_scale = Pipeline([("scaler", StandardScaler()), ("model", LogisticRegression(max_iter=1000))])
score_in = cross_val_score(pipe_scale, X, y, cv=cv)

print("\n[1] Масштабирование, датасет wine")
print(f"  scaler вне Pipeline:    accuracy {score_out.mean():.3f} ± {score_out.std():.3f}")
print(f"  scaler внутри Pipeline: accuracy {score_in.mean():.3f} ± {score_in.std():.3f}")
print("  Утечка есть, но для StandardScaler она обычно мала: среднее и дисперсия мало меняются от фолда к фолду")

# Часть 2. Отбор признаков на чистом шуме: здесь утечка видна явно
rng = np.random.RandomState(0)
X_noise = rng.normal(size=(200, 5000))
y_noise = rng.randint(0, 2, size=200)  # метки случайны, честная точность около 0.5
print(f"\n[2] Отбор признаков на шуме: {X_noise.shape[0]} x {X_noise.shape[1]}, "
      f"{human_size(X_noise.nbytes)} ({X_noise.nbytes} байт)")

# Вне пайплайна: SelectKBest смотрел на метки всех 200 строк и выбрал признаки,
# случайно коррелирующие с ними, в том числе на валидационных фолдах
X_selected = SelectKBest(f_classif, k=20).fit_transform(X_noise, y_noise)
leak = cross_val_score(LogisticRegression(max_iter=1000), X_selected, y_noise, cv=cv)

# Внутри пайплайна: отбор признаков повторяется на train-части каждого фолда
pipe_select = Pipeline([
    ("select", SelectKBest(f_classif, k=20)),
    ("model", LogisticRegression(max_iter=1000)),
])
honest = cross_val_score(pipe_select, X_noise, y_noise, cv=cv)

print(f"  SelectKBest вне Pipeline:    accuracy {leak.mean():.3f} ± {leak.std():.3f}")
print(f"  SelectKBest внутри Pipeline: accuracy {honest.mean():.3f} ± {honest.std():.3f}")

# Проверка механизма: оценка с утечкой должна быть заметно выше честной
gap = leak.mean() - honest.mean()
print(f"  Завышение оценки из-за утечки: {gap:+.3f}")
if gap < 0.1:
    print("ОШИБКА: эффект утечки не воспроизвёлся")
    sys.exit(1)
print("  Вывод: метрика вне Pipeline описывает не модель, а подглядывание в валидацию")
