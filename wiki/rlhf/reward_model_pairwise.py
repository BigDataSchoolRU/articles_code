# Пин: Python 3.12.8, torch 2.5.1 (CPU). Происхождение: код написан под прогон на стенде, на момент написания не запускался; цифры в статью берутся только из run_output.txt.
"""Часть 1. Модель награды RLHF на попарных предпочтениях (функция потерь Bradley-Terry).

Разметчик не ставит ответу абсолютную оценку, а выбирает лучший из двух.
Модель награды r(промпт, ответ) учится так, чтобы у выбранного ответа скаляр был выше:
    P(A лучше B) = sigmoid(r(A) - r(B)),   loss = -log P(победитель лучше проигравшего)
Энкодер игрушечный: эмбеддинги слов, усреднение, двухслойная голова. Хаб не нужен.
"""
import re

import torch
import torch.nn as nn
import torch.nn.functional as F

torch.manual_seed(0)


def human_size(n_bytes: float) -> str:
    """Размер в читаемых единицах с шагом 1024."""
    size = float(n_bytes)
    for unit in ("Б", "КБ", "МБ", "ГБ"):
        if size < 1024 or unit == "ГБ":
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} ГБ"


# Игрушечный датасет предпочтений: (промпт, ответ A, ответ B, какой выбрал разметчик).
# Закономерность простая: конкретный ответ по делу лучше отписки.
TRAIN = [
    ("Как удалить дубликаты в pandas?",
     "Вызовите метод drop_duplicates у датафрейма, параметр subset задаёт колонки.",
     "Не знаю, погугли сам.", "A"),
    ("Чем отличается list от tuple в Python?",
     "Это сложный вопрос, не знаю.",
     "Список изменяемый, кортеж неизменяемый и может быть ключом словаря.", "B"),
    ("Как посчитать число строк в таблице SQL?",
     "Выполните запрос SELECT COUNT со звёздочкой и именем таблицы.",
     "Погугли, это есть в интернете.", "A"),
    ("Что делает оператор JOIN?",
     "Не могу сказать, спроси кого-нибудь.",
     "Соединяет строки двух таблиц по условию, заданному после ON.", "B"),
    ("Как прочитать файл CSV в Python?",
     "Используйте функцию read_csv из pandas и передайте путь к файлу.",
     "Сам разберись, это просто.", "A"),
    ("Зачем нужен индекс в базе данных?",
     "Не знаю, спроси у администратора.",
     "Индекс ускоряет поиск строк по колонке ценой места и медленной записи.", "B"),
    ("Как объединить два датафрейма?",
     "Вызовите метод merge и задайте колонки соединения параметром on.",
     "Это сложный вопрос, погугли сам.", "A"),
    ("Что такое партиция в Kafka?",
     "Не могу сказать, разберись сам.",
     "Упорядоченный журнал сообщений внутри топика, единица параллелизма.", "B"),
    ("Как отсортировать список в Python?",
     "Вызовите метод sort у списка или функцию sorted для новой копии.",
     "Не знаю, это есть в интернете.", "A"),
    ("Что возвращает GROUP BY?",
     "Спроси кого-нибудь, не знаю.",
     "По одной строке на группу, агрегаты считаются внутри каждой группы.", "B"),
]

# Отложенные пары: в обучении не участвуют, по ним видно, переносится ли закономерность.
HOLDOUT = [
    ("Как переименовать колонку в pandas?",
     "Вызовите метод rename и передайте словарь в параметр columns.",
     "Не знаю, погугли сам.", "A"),
    ("Что делает оператор WHERE в SQL?",
     "Это сложный вопрос, спроси кого-нибудь.",
     "Оставляет строки таблицы, для которых условие истинно.", "B"),
]


def tokenize(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


def join(prompt: str, answer: str) -> str:
    # Модель награды оценивает ответ в контексте промпта, поэтому на вход идёт пара
    return f"{prompt} sep {answer}"


# Словарь строится только по обучающим парам: 0 это паддинг, 1 это неизвестное слово
vocab = {"<pad>": 0, "<unk>": 1}
for p, a, b, _ in TRAIN:
    for word in tokenize(join(p, a)) + tokenize(join(p, b)):
        vocab.setdefault(word, len(vocab))


def encode(texts: list[str]) -> torch.Tensor:
    rows = [[vocab.get(w, 1) for w in tokenize(t)] for t in texts]
    width = max(len(r) for r in rows)
    return torch.tensor([r + [0] * (width - len(r)) for r in rows])


class RewardModel(nn.Module):
    """Текст -> один скаляр. В настоящем RLHF на этом месте стоит LLM со скалярной головой."""

    def __init__(self, vocab_size: int, dim: int = 32):
        super().__init__()
        self.emb = nn.Embedding(vocab_size, dim, padding_idx=0)
        self.head = nn.Sequential(nn.Linear(dim, dim), nn.Tanh(), nn.Linear(dim, 1))

    def forward(self, ids: torch.Tensor) -> torch.Tensor:
        mask = (ids != 0).unsqueeze(-1).float()
        pooled = (self.emb(ids) * mask).sum(1) / mask.sum(1).clamp(min=1.0)
        return self.head(pooled).squeeze(-1)


def split(pairs):
    """Раскладываем пары на победителя и проигравшего по метке разметчика."""
    win = [join(p, a if w == "A" else b) for p, a, b, w in pairs]
    lose = [join(p, b if w == "A" else a) for p, a, b, w in pairs]
    return encode(win), encode(lose)


def bradley_terry_loss(r_win: torch.Tensor, r_lose: torch.Tensor) -> torch.Tensor:
    # -log sigmoid(r_win - r_lose) в численно устойчивой записи через softplus
    return F.softplus(-(r_win - r_lose)).mean()


@torch.no_grad()
def show(model: RewardModel, title: str, pairs) -> None:
    print(title)
    for p, a, b, w in pairs:
        r_a = model(encode([join(p, a)])).item()
        r_b = model(encode([join(p, b)])).item()
        p_a = torch.sigmoid(torch.tensor(r_a - r_b)).item()
        print(f"  выбор разметчика: {w} | r(A)={r_a:+.3f} r(B)={r_b:+.3f} | P(A лучше B)={p_a:.3f} | {p}")


model = RewardModel(len(vocab))
n_params = sum(p.numel() for p in model.parameters())
n_bytes = sum(p.numel() * p.element_size() for p in model.parameters())
print(f"torch {torch.__version__}")
print(f"пар в обучении: {len(TRAIN)}, отложенных: {len(HOLDOUT)}, слов в словаре: {len(vocab)}")
print(f"модель награды: {n_params} параметров, {human_size(n_bytes)}")

show(model, "ДО обучения, обучающие пары (первые две):", TRAIN[:2])
show(model, "ДО обучения, отложенные пары:", HOLDOUT)

win_ids, lose_ids = split(TRAIN)
opt = torch.optim.Adam(model.parameters(), lr=1e-2, weight_decay=1e-4)

print("обучение:")
for epoch in range(201):
    r_win, r_lose = model(win_ids), model(lose_ids)
    loss = bradley_terry_loss(r_win, r_lose)
    if epoch % 50 == 0:
        # Доля пар, где модель согласна с разметчиком
        acc = (r_win > r_lose).float().mean().item()
        print(f"  эпоха {epoch:3d} | loss={loss.item():.4f} | согласие с разметкой={acc:.2f}")
    opt.zero_grad()
    loss.backward()
    opt.step()

show(model, "ПОСЛЕ обучения, обучающие пары (первые две):", TRAIN[:2])
show(model, "ПОСЛЕ обучения, отложенные пары:", HOLDOUT)

with torch.no_grad():
    hw, hl = split(HOLDOUT)
    hold_acc = (model(hw) > model(hl)).float().mean().item()
print(f"согласие с разметкой на отложенных парах: {hold_acc:.2f}")
# Функция потерь зависит только от разности r(A) - r(B): абсолютное значение награды
# определено с точностью до сдвига, сравнивать имеет смысл только ответы между собой.
print("замечание: значим только знак и величина разности r(A) - r(B), не сами числа")
