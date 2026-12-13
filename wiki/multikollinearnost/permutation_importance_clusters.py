# Пины: Python 3.12.7, scikit-learn 1.5.2, scipy 1.14.1, numpy 1.26.4. Схема по примеру scikit-learn plot_permutation_importance_multicollinear.
"""Шаг 4. Как коллинеарность искажает permutation importance и как
кластеризация признаков по корреляции Спирмена это исправляет."""
from collections import defaultdict

import numpy as np
import scipy
import sklearn
from scipy.cluster import hierarchy
from scipy.spatial.distance import squareform
from scipy.stats import spearmanr
from sklearn.datasets import load_breast_cancer
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.model_selection import train_test_split

print(f"scikit-learn {sklearn.__version__}, scipy {scipy.__version__}, numpy {np.__version__}")

# Датасет встроен в scikit-learn, сеть не нужна
data = load_breast_cancer()
X, y, names = data.data, data.target, np.array(data.feature_names)
X_train, X_test, y_train, y_test = train_test_split(X, y, random_state=42)


def top_importances(cols, label):
    """Обучаем лес на подмножестве столбцов и печатаем топ permutation importance."""
    clf = RandomForestClassifier(n_estimators=100, random_state=42)
    clf.fit(X_train[:, cols], y_train)
    acc = clf.score(X_test[:, cols], y_test)
    r = permutation_importance(clf, X_test[:, cols], y_test, n_repeats=10, random_state=42)
    print(f"\n{label}: признаков {len(cols)}, accuracy на тесте {acc:.3f}")
    for i in r.importances_mean.argsort()[::-1][:5]:
        print(f"  {names[cols][i]:<25} {r.importances_mean[i]:.4f} +/- {r.importances_std[i]:.4f}")


# До: перемешивание одного признака почти не вредит, потому что его
# информацию дублируют коррелированные соседи => важности занижены
all_cols = np.arange(X.shape[1])
top_importances(all_cols, "Все признаки")

# Кластеризация: расстояние 1 - |rho Спирмена|, иерархия Уорда
corr = spearmanr(X).correlation
corr = (corr + corr.T) / 2          # симметризуем численно
np.fill_diagonal(corr, 1)
dist = 1 - np.abs(corr)
linkage = hierarchy.ward(squareform(dist))
cluster_ids = hierarchy.fcluster(linkage, 1, criterion="distance")

# Из каждого кластера оставляем по одному представителю
clusters = defaultdict(list)
for idx, cid in enumerate(cluster_ids):
    clusters[cid].append(idx)
selected = np.array([v[0] for v in clusters.values()])
print(f"\nКластеров при пороге 1: {len(clusters)}")
for cid, members in clusters.items():
    print(f"  кластер {cid}: {', '.join(names[members])}")

# После: важности перестают размазываться по дублирующим признакам
top_importances(selected, "Представители кластеров")
