# torch 2.5.1 (CPU), scikit-learn 1.5.2, Python 3.12: пины из compose.yaml. Loss написан по Hinton et al. 2015 (arXiv:1503.02531), на стенде код ещё не запускался, цифр прогона здесь нет. Происхождение: проверено прогоном на стенде 2026-12-18.
"""Дистилляция модели на наборе digits: учитель, ученик на метках, ученик с дистилляцией.

Один запуск на CPU, данные встроены в scikit-learn, сеть не нужна.
Значения T и ALPHA ниже взяты для демонстрации механизма, это не рекомендация.
"""
import statistics
import sys

import sklearn
import torch
import torch.nn as nn
import torch.nn.functional as F
from sklearn.datasets import load_digits
from sklearn.model_selection import train_test_split

T = 4.0          # температура softmax для мягких целей
ALPHA = 0.5      # вес мягкого члена loss, (1 - ALPHA) идёт на метки
BATCH = 64
TEACHER_EPOCHS = 60
STUDENT_EPOCHS = 100
LR = 1e-3
STUDENT_SEEDS = [0, 1, 2, 3, 4]   # несколько запусков, чтобы видеть шум


def readable_size(n_bytes):
    """Размер в КБ, МБ, ГБ с шагом 1024."""
    value = float(n_bytes)
    for unit in ("Б", "КБ", "МБ", "ГБ"):
        if value < 1024 or unit == "ГБ":
            return f"{value:.0f} {unit}" if unit == "Б" else f"{value:.1f} {unit}"
        value /= 1024


def make_teacher():
    # Широкий MLP: заведомо избыточен для 64 признаков
    return nn.Sequential(
        nn.Linear(64, 256), nn.ReLU(),
        nn.Linear(256, 256), nn.ReLU(),
        nn.Linear(256, 10),
    )


def make_student():
    # Узкий MLP: один скрытый слой на 8 нейронов
    return nn.Sequential(
        nn.Linear(64, 8), nn.ReLU(),
        nn.Linear(8, 10),
    )


def count_params(model):
    return sum(p.numel() for p in model.parameters())


def distillation_loss(student_logits, teacher_logits, labels, temperature, alpha):
    """Два члена функции потерь ученика.

    Мягкий член: KL между распределениями учителя и ученика при температуре T.
    Множитель T^2 возвращает градиентам мягкого члена исходный масштаб:
    при делении логитов на T они уменьшаются примерно в T^2 раз.
    Жёсткий член: обычная кросс-энтропия с метками при T = 1.
    """
    soft_student = F.log_softmax(student_logits / temperature, dim=1)
    soft_teacher = F.softmax(teacher_logits / temperature, dim=1)
    soft = F.kl_div(soft_student, soft_teacher, reduction="batchmean") * temperature ** 2
    hard = F.cross_entropy(student_logits, labels)
    return alpha * soft + (1.0 - alpha) * hard


def train(model, x, y, epochs, seed, teacher=None):
    """Цикл обучения. Если передан teacher, ученик учится с дистилляцией."""
    gen = torch.Generator().manual_seed(seed)
    opt = torch.optim.Adam(model.parameters(), lr=LR)
    if teacher is not None:
        teacher.eval()
    model.train()
    for _ in range(epochs):
        order = torch.randperm(x.shape[0], generator=gen)
        for start in range(0, x.shape[0], BATCH):
            idx = order[start:start + BATCH]
            xb, yb = x[idx], y[idx]
            logits = model(xb)
            if teacher is None:
                loss = F.cross_entropy(logits, yb)
            else:
                # Учитель только считает логиты: под no_grad градиент в него не идёт
                with torch.no_grad():
                    teacher_logits = teacher(xb)
                loss = distillation_loss(logits, teacher_logits, yb, T, ALPHA)
            opt.zero_grad()
            loss.backward()
            opt.step()
    return model


@torch.no_grad()
def accuracy(model, x, y):
    model.eval()
    return (model(x).argmax(dim=1) == y).float().mean().item()


def main():
    torch.set_num_threads(2)
    print(f"python {sys.version.split()[0]}, torch {torch.__version__}, scikit-learn {sklearn.__version__}")
    print(f"T={T}, alpha={ALPHA}, batch={BATCH}, lr={LR}, "
          f"эпох учителя {TEACHER_EPOCHS}, эпох ученика {STUDENT_EPOCHS}")

    # Набор digits: 1797 картинок 8x8, значения пикселей 0..16, 10 классов
    digits = load_digits()
    x = torch.tensor(digits.data, dtype=torch.float32) / 16.0
    y = torch.tensor(digits.target, dtype=torch.long)
    x_train, x_test, y_train, y_test = train_test_split(
        x, y, test_size=0.5, random_state=0, stratify=y
    )
    data_bytes = x.numel() * x.element_size()
    print(f"данные: {x.shape[0]} примеров, {x.shape[1]} признаков, float32, {readable_size(data_bytes)}")
    print(f"train {x_train.shape[0]}, test {x_test.shape[0]}")

    # Шаг 1. Учитель на метках
    torch.manual_seed(0)
    teacher = train(make_teacher(), x_train, y_train, TEACHER_EPOCHS, seed=0)
    teacher_acc = accuracy(teacher, x_test, y_test)

    # Шаги 2 и 3. Один и тот же ученик: только метки и метки плюс мягкие цели.
    # Для каждой пары стартовые веса одинаковые, отличается только loss.
    plain_accs, distilled_accs = [], []
    for seed in STUDENT_SEEDS:
        torch.manual_seed(seed)
        plain = train(make_student(), x_train, y_train, STUDENT_EPOCHS, seed=seed)
        torch.manual_seed(seed)
        distilled = train(make_student(), x_train, y_train, STUDENT_EPOCHS, seed=seed, teacher=teacher)
        plain_accs.append(accuracy(plain, x_test, y_test))
        distilled_accs.append(accuracy(distilled, x_test, y_test))
        print(f"seed {seed}: ученик на метках {plain_accs[-1]:.4f}, "
              f"ученик с дистилляцией {distilled_accs[-1]:.4f}")

    t_params = count_params(teacher)
    s_params = count_params(make_student())
    print()
    print("ИТОГ (accuracy на test)")
    print(f"учитель:               параметров {t_params} ({readable_size(t_params * 4)} во float32), "
          f"accuracy {teacher_acc:.4f}")
    print(f"ученик на метках:      параметров {s_params} ({readable_size(s_params * 4)} во float32), "
          f"accuracy среднее {statistics.mean(plain_accs):.4f}, "
          f"мин {min(plain_accs):.4f}, макс {max(plain_accs):.4f}")
    print(f"ученик с дистилляцией: параметров {s_params} ({readable_size(s_params * 4)} во float32), "
          f"accuracy среднее {statistics.mean(distilled_accs):.4f}, "
          f"мин {min(distilled_accs):.4f}, макс {max(distilled_accs):.4f}")
    diff = statistics.mean(distilled_accs) - statistics.mean(plain_accs)
    spread = statistics.pstdev(plain_accs)
    print(f"разница средних {diff:+.4f}, разброс ученика на метках по seed (std) {spread:.4f}")
    if abs(diff) <= spread:
        print("вывод: разница в пределах шума по seed, выигрыш дистилляции на этом наборе не показан")
    else:
        print("вывод: разница больше разброса по seed")


if __name__ == "__main__":
    main()
