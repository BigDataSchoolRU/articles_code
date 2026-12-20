# Пин: python 3.11.9, datasets==3.1.0. Происхождение: проверено прогоном на стенде 2026-12-20.
"""Мини-датасет предпочтений для DPO: тройки prompt / chosen / rejected."""
import json
import os
import sys
import tempfile

import datasets
from datasets import Dataset, load_dataset

datasets.disable_progress_bars()


def human_size(n: int) -> str:
    """Размер в читаемых единицах с шагом 1024."""
    x, i, units = float(n), 0, ["байт", "КБ", "МБ", "ГБ"]
    while x >= 1024 and i < len(units) - 1:
        x /= 1024
        i += 1
    return f"{int(x)} {units[0]}" if i == 0 else f"{x:.1f} {units[i]}"


# Одна тройка = один акт сравнения: на этот prompt ответ chosen лучше ответа rejected.
# Предпочтение здесь простое и однородное: короткий ответ по делу против уклончивой "воды".
FILLER_A = " Well, that is a great question, and there are many ways to look at it."
FILLER_B = " It really depends on a lot of things, so it is hard to say for sure."
TRIPLES = [
    {"prompt": "Question: What does SQL stand for?\nAnswer:",
     "chosen": " Structured Query Language.", "rejected": FILLER_A},
    {"prompt": "Question: What is the capital of France?\nAnswer:",
     "chosen": " Paris.", "rejected": FILLER_B},
    {"prompt": "Question: How many bits are in a byte?\nAnswer:",
     "chosen": " Eight.", "rejected": FILLER_A},
    {"prompt": "Question: Which language is PyTorch written for?\nAnswer:",
     "chosen": " Python.", "rejected": FILLER_B},
    {"prompt": "Question: What does CPU stand for?\nAnswer:",
     "chosen": " Central Processing Unit.", "rejected": FILLER_A},
    {"prompt": "Question: What is the chemical formula of water?\nAnswer:",
     "chosen": " H2O.", "rejected": FILLER_B},
    {"prompt": "Question: What does HTTP stand for?\nAnswer:",
     "chosen": " HyperText Transfer Protocol.", "rejected": FILLER_A},
    {"prompt": "Question: Which planet is known as the Red Planet?\nAnswer:",
     "chosen": " Mars.", "rejected": FILLER_B},
]

REQUIRED = ("prompt", "chosen", "rejected")


def validate(ds: Dataset) -> list[str]:
    """Минимальные проверки, без которых пара не несёт сигнала предпочтения."""
    problems = []
    missing = [c for c in REQUIRED if c not in ds.column_names]
    if missing:
        return [f"нет колонок: {missing}"]
    for i, row in enumerate(ds):
        if not all(isinstance(row[c], str) and row[c].strip() for c in REQUIRED):
            problems.append(f"строка {i}: пустое или нестроковое поле")
        elif row["chosen"] == row["rejected"]:
            # Одинаковые ответы дают нулевую разность лог-отношений и нулевой градиент.
            problems.append(f"строка {i}: chosen совпадает с rejected")
    return problems


def main() -> int:
    print(f"версии: python {sys.version.split()[0]}, datasets {datasets.__version__}")

    # 1. Датасет в памяти: три строковые колонки, больше ничего не требуется.
    ds = Dataset.from_list(TRIPLES)
    print(f"строк: {ds.num_rows}, колонки: {ds.column_names}")
    print(f"типы: { {name: str(feat.dtype) for name, feat in ds.features.items()} }")

    # 2. Тот же датасет на диске: JSON Lines, одна тройка на строку.
    path = os.path.join(tempfile.mkdtemp(prefix="dpo_"), "preferences.jsonl")
    with open(path, "w", encoding="utf-8") as f:
        for row in TRIPLES:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"файл: {path}, размер: {human_size(os.path.getsize(path))}")
    with open(path, encoding="utf-8") as f:
        print(f"первая строка файла: {f.readline().rstrip()}")

    # 3. Чтение обратно тем же способом, каким грузят реальный датасет предпочтений.
    loaded = load_dataset("json", data_files=path, split="train")
    same = loaded.to_list() == TRIPLES
    print(f"после чтения с диска строк: {loaded.num_rows}, совпадает с исходным: {same}")

    # 4. Проверка корректности троек.
    problems = validate(loaded)
    print(f"проблем в датасете: {len(problems)}")
    for p in problems:
        print(f"  {p}")

    # 5. Как выглядит одна тройка глазами метода.
    row = loaded[0]
    print("пример тройки:")
    for col in REQUIRED:
        print(f"  {col:<8} = {row[col]!r}")

    return 0 if same and not problems else 1


if __name__ == "__main__":
    sys.exit(main())
