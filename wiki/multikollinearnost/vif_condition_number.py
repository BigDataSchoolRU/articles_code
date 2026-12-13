# Пины: Python 3.12.7, numpy 1.26.4, statsmodels 0.14.4. Код по документации statsmodels (variance_inflation_factor) и схеме BKW.
"""Мультиколлинеарность как свойство всей матрицы плана X.

Шаг 1: синтетический X, где x3 почти линейная комбинация x1 и x2.
Шаг 2: VIF вручную через вспомогательную регрессию и сверка со statsmodels.
Шаг 3: определитель корреляционной матрицы, число обусловленности и
       разложение дисперсии по Belsley-Kuh-Welsch (BKW) на SVD.
"""
import numpy as np
import statsmodels
import statsmodels.api as sm
from statsmodels.stats.outliers_influence import variance_inflation_factor

print(f"numpy {np.__version__}, statsmodels {statsmodels.__version__}")

# --- Шаг 1. Матрица плана с почти линейной зависимостью ---
rng = np.random.default_rng(42)
n = 500
x1 = rng.normal(size=n)
x2 = rng.normal(size=n)
x3 = 0.6 * x1 + 0.4 * x2 + rng.normal(scale=0.05, size=n)  # частичная, не полная зависимость
x4 = rng.normal(size=n)                                      # независимый признак
names = ["x1", "x2", "x3", "x4"]
X = np.column_stack([x1, x2, x3, x4])

# Попарные корреляции: ни одна пара не обязана быть экстремальной,
# проблема видна только при взгляде на все столбцы сразу
corr = np.corrcoef(X, rowvar=False)
print("\nКорреляционная матрица:")
print(np.round(corr, 3))
print(f"det(R) = {np.linalg.det(corr):.6f}  (близко к 0 => столбцы почти зависимы)")

# --- Шаг 2. VIF вручную и через statsmodels ---
# statsmodels ожидает, что константа уже есть в exog
exog = sm.add_constant(X)
print("\nVIF: вручную (1/(1-R^2)) против statsmodels")
for j, name in enumerate(names):
    y_aux = X[:, j]
    others = sm.add_constant(np.delete(X, j, axis=1))
    r2 = sm.OLS(y_aux, others).fit().rsquared       # вспомогательная регрессия x_j на остальные
    vif_manual = 1.0 / (1.0 - r2)
    vif_sm = variance_inflation_factor(exog, j + 1)  # +1: столбец 0 это константа
    assert np.isclose(vif_manual, vif_sm, rtol=1e-8), name
    print(f"{name}: R^2_aux={r2:.4f}  VIF_manual={vif_manual:9.2f}  VIF_statsmodels={vif_sm:9.2f}")

# Что это значит для оценок: стандартная ошибка коэффициента при x1
# с x3 в модели и без него (истинная модель от x3 не зависит)
y = 1 + 2 * x1 + 3 * x2 + 1 * x4 + rng.normal(size=n)
full = sm.OLS(y, exog).fit()
reduced = sm.OLS(y, sm.add_constant(np.column_stack([x1, x2, x4]))).fit()
print(f"\nSE(b_x1) с x3:  {full.bse[1]:.4f}")
print(f"SE(b_x1) без x3: {reduced.bse[1]:.4f}")
print(f"Отношение дисперсий: {(full.bse[1] / reduced.bse[1]) ** 2:.1f}")

# --- Шаг 3. Число обусловленности и BKW ---
# BKW: столбцы (включая константу) масштабируются к единичной длине, без центрирования
Z = exog / np.linalg.norm(exog, axis=0)
U, s, Vt = np.linalg.svd(Z, full_matrices=False)
cond = s.max() / s.min()
print(f"\nСингулярные числа: {np.round(s, 4)}")
print(f"Число обусловленности kappa = {cond:.1f}")

# Индексы обусловленности и доли дисперсии коэффициентов по компонентам
cond_idx = s.max() / s
V = Vt.T
phi = (V ** 2) / (s ** 2)            # phi[k, j]: вклад компоненты j в дисперсию коэффициента k
pi = phi / phi.sum(axis=1, keepdims=True)
cols = ["const"] + names
print("\nBKW: индекс обусловленности и доли дисперсии")
print("index   " + "  ".join(f"{c:>6}" for c in cols))
for j in np.argsort(cond_idx):
    print(f"{cond_idx[j]:6.1f}  " + "  ".join(f"{pi[k, j]:6.2f}" for k in range(len(cols))))
print("Строка с наибольшим индексом и большими долями у нескольких коэффициентов"
      " показывает, какие признаки участвуют в зависимости.")
