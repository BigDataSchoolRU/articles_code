# Пин: python 3.12.7 (образ python:3.12.7-slim), scikit-learn==1.5.2 (ставится в compose.yaml; numpy приходит зависимостью, pandas не нужен). Происхождение: код написан по документации scikit-learn и CRISP-DM 1.0; прогон на pandas упал, версия переписана на numpy-массивы и проверена реальным прогоном selfcheck.sh на стенде 16.12.2026 (Python 3.12.7, scikit-learn 1.5.2).
import os
import tempfile

import joblib
import numpy as np
import sklearn
from sklearn.datasets import load_breast_cancer
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

# Порог метрики: ниже него результат не считаем знанием (это решение аналитика, не правило библиотеки)
THRESHOLD = 0.90
SEED = 42


def readable(n: int) -> str:
    # Размер в читаемых единицах, шаг 1024
    size = float(n)
    for unit in ("Б", "КБ", "МБ", "ГБ"):
        if size < 1024 or unit == "ГБ":
            return f"{size:.2f} {unit}" if unit != "Б" else f"{int(size)} Б"
        size /= 1024


print("scikit-learn:", sklearn.__version__)

# --- Фаза 2. Data understanding: смотрим на данные до любых алгоритмов ---
# as_frame=False (по умолчанию): данные приходят как numpy-массивы, pandas не требуется
data = load_breast_cancer()
X, y = data.data, data.target
names = list(data.feature_names)
print(f"\n[understanding] строк: {X.shape[0]}, признаков: {X.shape[1]}")
counts = np.bincount(y)
print("[understanding] классы:", {str(data.target_names[i]): int(c) for i, c in enumerate(counts)})
print("[understanding] пропусков всего:", int(np.isnan(X).sum()))
for col in ("mean radius", "mean texture", "mean area"):
    v = X[:, names.index(col)]
    print(f"[understanding] {col}: min {v.min():.2f}, mean {v.mean():.2f}, max {v.max():.2f}")

# --- Фаза 3. Data preparation: всё, что учится на данных, живёт внутри Pipeline ---
# Отложенная выборка имитирует «новые» строки для фазы deployment
X_train, X_new, y_train, y_new = train_test_split(
    X, y, test_size=0.1, stratify=y, random_state=SEED
)
model = Pipeline([
    ("scale", StandardScaler()),  # для дерева не обязателен, показывает место подготовки в конвейере
    ("tree", DecisionTreeClassifier(max_depth=4, random_state=SEED)),
])

# --- Фаза 5. Evaluation: мера качества решает, признаём ли результат знанием ---
# Кросс-валидация по Pipeline: scaler обучается только на train-части каждого фолда
scores = cross_val_score(model, X_train, y_train, cv=5, scoring="accuracy")
mean = scores.mean()
print(f"\n[evaluation] accuracy по фолдам: {[round(float(s), 3) for s in scores]}")
print(f"[evaluation] среднее: {mean:.3f}, порог: {THRESHOLD}")
if mean < THRESHOLD:
    print("[evaluation] ниже порога: результат не принимаем, возврат к подготовке или моделированию")
    raise SystemExit(0)
print("[evaluation] порог пройден: закономерность принимаем как знание для решений")

# --- Фаза 4. Modeling: итоговая модель на всей обучающей части ---
model.fit(X_train, y_train)
tree = model.named_steps["tree"]
print(f"\n[modeling] глубина дерева: {tree.get_depth()}, листьев: {tree.get_n_leaves()}")
top = sorted(zip(names, tree.feature_importances_), key=lambda p: -p[1])[:3]
for name, imp in top:
    print(f"[modeling] признак {name}: важность {imp:.3f}")

# --- Фаза 6. Deployment: сохраняем конвейер целиком и предсказываем на новых строках ---
with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, "model.joblib")
    joblib.dump(model, path)
    print(f"\n[deployment] файл модели: {readable(os.path.getsize(path))}")
    loaded = joblib.load(path)
    sample = X_new[:5]
    pred = loaded.predict(sample)
    print("[deployment] предсказание:", pred.tolist())
    print("[deployment] факт:        ", y_new[:5].tolist())
    print(f"[deployment] accuracy на {len(X_new)} новых строках: {loaded.score(X_new, y_new):.3f}")
