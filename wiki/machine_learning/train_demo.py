# scikit-learn==1.7.2 (пин в requirements.txt, версию сверить на стенде), Python 3.12. Происхождение: код написан по пользовательской документации scikit-learn (датасет digits, LogisticRegression, DecisionTreeClassifier, joblib); числа в статью брать только из run_output.txt реального прогона.
import os
import tempfile

import joblib
import sklearn
from sklearn.datasets import load_digits
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier


def human_size(n):
    # Читаемые единицы с шагом 1024
    size = float(n)
    for unit in ("Б", "КБ", "МБ", "ГБ"):
        if size < 1024 or unit == "ГБ":
            return f"{size:.2f} {unit}" if unit != "Б" else f"{int(size)} Б"
        size /= 1024


print("scikit-learn", sklearn.__version__)

# Обучающие данные: 1797 картинок 8x8 (64 признака), 10 классов (цифры 0-9)
X, y = load_digits(return_X_y=True)
print("данные: X", X.shape, "y", y.shape)

# Откладываем test: модель его не видит при обучении
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.25, random_state=42, stratify=y
)
print("train:", X_train.shape[0], "test:", X_test.shape[0])

# 1. LogisticRegression: fit подбирает параметры модели (coef_, intercept_)
logreg = LogisticRegression(max_iter=5000)
logreg.fit(X_train, y_train)
print("LogisticRegression coef_:", logreg.coef_.shape, "intercept_:", logreg.intercept_.shape)
print("число обученных параметров:", logreg.coef_.size + logreg.intercept_.size)

# predict для новых данных и score (accuracy) на train и test
print("predict первых 10 test:", logreg.predict(X_test[:10]).tolist())
print("истинные ответы        :", y_test[:10].tolist())
print(f"LogisticRegression accuracy train={logreg.score(X_train, y_train):.4f} test={logreg.score(X_test, y_test):.4f}")

# 2. Контраст: дерево без ограничения глубины запоминает train
tree = DecisionTreeClassifier(random_state=42)
tree.fit(X_train, y_train)
tr, te = tree.score(X_train, y_train), tree.score(X_test, y_test)
print(f"DecisionTree (без max_depth) глубина={tree.get_depth()} листьев={tree.get_n_leaves()}")
print(f"DecisionTree accuracy train={tr:.4f} test={te:.4f} разрыв={tr - te:.4f}")

# То же дерево с ограничением глубины: разрыв обычно меньше
shallow = DecisionTreeClassifier(max_depth=5, random_state=42).fit(X_train, y_train)
tr2, te2 = shallow.score(X_train, y_train), shallow.score(X_test, y_test)
print(f"DecisionTree (max_depth=5) accuracy train={tr2:.4f} test={te2:.4f} разрыв={tr2 - te2:.4f}")

# 3. Сохранение обученной модели и загрузка обратно
path = os.path.join(tempfile.mkdtemp(), "digits_logreg.joblib")
joblib.dump(logreg, path)
print("модель сохранена, размер файла:", human_size(os.path.getsize(path)))
loaded = joblib.load(path)
print(f"после загрузки test accuracy={loaded.score(X_test, y_test):.4f}")
