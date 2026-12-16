# Демо к статье «Классификация». Пин: scikit-learn 1.6.1, Python 3.12 (python:3.12.8-slim).
# Происхождение: код написан по документации scikit-learn (supervised learning, model_evaluation); вывод прогона в этот файл не вставлялся.
import numpy as np
from sklearn.datasets import load_iris
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.metrics import accuracy_score, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

SEED = 42

# Встроенный датасет: 150 объектов, 4 признака, 3 класса (категориальная целевая переменная)
iris = load_iris()
X, y = iris.data, iris.target
names = list(iris.target_names)
features = list(iris.feature_names)
print("sklearn-датасет iris: объектов", X.shape[0], "признаков", X.shape[1], "классов", len(names))

# Стратифицированное разбиение: доли классов в train и test совпадают
X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.3, stratify=y, random_state=SEED)


def report(title, y_true, y_pred):
    """Печатает accuracy и матрицу ошибок (строки: истинный класс, столбцы: предсказанный)."""
    print(f"\n== {title}")
    print("accuracy:", round(accuracy_score(y_true, y_pred), 4))
    print("матрица ошибок (строки истина, столбцы предсказание), порядок классов:", names)
    print(confusion_matrix(y_true, y_pred))


# 1. Искусственная классификация: основание и границы задаёт человек, обучения нет.
# Основание: длина лепестка (petal length, см). Пороги выбраны вручную.
idx_petal = features.index("petal length (cm)")


def rule_based(petal_len):
    if petal_len < 2.5:
        return 0  # setosa
    if petal_len < 4.8:
        return 1  # versicolor
    return 2      # virginica


y_rule = np.array([rule_based(v) for v in X_te[:, idx_petal]])
report("Правило по внешнему признаку (без обучения)", y_te, y_rule)

# 2. Одномерная постановка: модель обучается на одном признаке, границы находятся из данных
X1_tr, X1_te = X_tr[:, [idx_petal]], X_te[:, [idx_petal]]
lda1 = LinearDiscriminantAnalysis().fit(X1_tr, y_tr)
report("LDA, один признак (petal length)", y_te, lda1.predict(X1_te))

# 3. Многомерная постановка: все четыре признака
lda4 = LinearDiscriminantAnalysis().fit(X_tr, y_tr)
report("LDA, четыре признака", y_te, lda4.predict(X_te))

# Небольшая нейросеть; масштабирование внутри pipeline, чтобы не подглядывать в test
mlp = make_pipeline(
    StandardScaler(),
    MLPClassifier(hidden_layer_sizes=(16,), max_iter=2000, random_state=SEED),
).fit(X_tr, y_tr)
report("MLPClassifier (16 нейронов), четыре признака", y_te, mlp.predict(X_te))

# Разница механизмов: правило не зависит от обучающей выборки, модель зависит
print("\nПравило: пороги 2.5 и 4.8 заданы человеком. Модель: границы получены из X_tr, y_tr.")
