# Демо к статье «Точность распознавания». Версии: Python 3 и scikit-learn не зафиксированы разведкой, фактические версии печатаются в начале вывода. Происхождение: код написан по описанию API sklearn.metrics (accuracy_score, confusion_matrix, precision_score, recall_score, f1_score), результат даёт реальный прогон selfcheck.sh.
import math
import sys

import numpy as np
import sklearn
from sklearn.datasets import make_classification
from sklearn.dummy import DummyClassifier
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score,
                             precision_score, recall_score)
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier

print(f"python {sys.version.split()[0]}, numpy {np.__version__}, scikit-learn {sklearn.__version__}")

# 1. Синтетика с дисбалансом: ~95% класса 0 и ~5% класса 1, плюс шум в метках
X, y = make_classification(
    n_samples=5000, n_features=20, n_informative=5,
    weights=[0.95, 0.05], flip_y=0.03, class_sep=0.8, random_state=42,
)
# stratify сохраняет долю классов в обеих частях
X_tr, X_te, y_tr, y_te = train_test_split(
    X, y, test_size=0.3, stratify=y, random_state=42)
print(f"доля класса 1: train={y_tr.mean():.3f}, test={y_te.mean():.3f}")

# 2. Обучающая и отложенная выборка: дерево без ограничения глубины запоминает train
clf = DecisionTreeClassifier(random_state=42).fit(X_tr, y_tr)
acc_train = accuracy_score(y_tr, clf.predict(X_tr))
acc_test = accuracy_score(y_te, clf.predict(X_te))
print("\n== Обучающая и тестовая выборка ==")
print(f"accuracy на обучающей: {acc_train:.4f} (завышена, модель видела эти объекты)")
print(f"accuracy на тестовой:  {acc_test:.4f} (честная оценка)")

# 3. Матрица ошибок и формула через TP/FP/FN/TN (положительный класс = 1)
y_pred = clf.predict(X_te)
cm = confusion_matrix(y_te, y_pred, labels=[0, 1])
tn, fp, fn, tp = cm.ravel()
print("\n== Confusion matrix (строки: истина, столбцы: прогноз) ==")
print(cm)
print(f"TP={tp} FP={fp} FN={fn} TN={tn}")

accuracy = (tp + tn) / (tp + tn + fp + fn)
error_rate = (fp + fn) / (tp + tn + fp + fn)
# Ручная формула должна совпасть с accuracy_score
assert math.isclose(accuracy, accuracy_score(y_te, y_pred))
# accuracy + доля ошибок = 1: арифметическое следствие определений
assert math.isclose(accuracy + error_rate, 1.0)
print(f"accuracy={accuracy:.4f} error={error_rate:.4f} сумма={accuracy + error_rate:.4f}")

# 4. Провал accuracy на дисбалансе: модель, всегда отвечающая «0»
dummy = DummyClassifier(strategy="most_frequent").fit(X_tr, y_tr)
d_pred = dummy.predict(X_te)


def report(name, pred):
    # zero_division=0: если положительных прогнозов нет, precision считаем нулём
    print(f"{name:<22} accuracy={accuracy_score(y_te, pred):.4f} "
          f"precision={precision_score(y_te, pred, zero_division=0):.4f} "
          f"recall={recall_score(y_te, pred, zero_division=0):.4f} "
          f"F1={f1_score(y_te, pred, zero_division=0):.4f}")


print("\n== Accuracy против precision/recall/F1 на тесте ==")
report("всегда класс 0", d_pred)
report("дерево решений", y_pred)
