# Пин: python 3.11.9, torch==2.5.1, transformers==4.46.3, trl==0.12.2, datasets==3.1.0, accelerate==1.1.1, модель openai-community/gpt2. Происхождение: проверено прогоном на стенде 2026-12-20.
"""Короткий запуск DPOTrainer на CPU: loss по шагам и лог-вероятности chosen / rejected до и после."""
import math
import sys

import datasets
import torch
import torch.nn.functional as F
import transformers
import trl
from datasets import Dataset
from transformers import AutoModelForCausalLM, AutoTokenizer
from trl import DPOConfig, DPOTrainer

datasets.disable_progress_bars()

MODEL = "openai-community/gpt2"
BETA = 0.1
MAX_STEPS = 30

# Тот же мини-датасет, что в dpo_preference_dataset.py: ответ по делу против уклончивой "воды".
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
# Тройка, которой нет в обучении: по ней видно, переносится ли предпочтение на новый prompt.
HELD_OUT = {"prompt": "Question: What does RAM stand for?\nAnswer:",
            "chosen": " Random Access Memory.", "rejected": FILLER_A}


def human_size(n: int) -> str:
    """Размер в читаемых единицах с шагом 1024."""
    x, i, units = float(n), 0, ["байт", "КБ", "МБ", "ГБ"]
    while x >= 1024 and i < len(units) - 1:
        x /= 1024
        i += 1
    return f"{int(x)} {units[0]}" if i == 0 else f"{x:.1f} {units[i]}"


def completion_logprob(model, tok, prompt: str, completion: str) -> float:
    """log p(completion | prompt): сумма лог-вероятностей токенов ответа, BOS + prompt + completion + EOS."""
    prompt_ids = [tok.bos_token_id] + tok(prompt, add_special_tokens=False)["input_ids"]
    comp_ids = tok(completion, add_special_tokens=False)["input_ids"] + [tok.eos_token_id]
    ids = torch.tensor([prompt_ids + comp_ids], device=next(model.parameters()).device)
    with torch.no_grad():
        logits = model(input_ids=ids).logits
    logp = torch.log_softmax(logits[0, :-1], dim=-1)
    token_logp = logp.gather(1, ids[0, 1:].unsqueeze(1)).squeeze(1)
    return token_logp[len(prompt_ids) - 1:].sum().item()


def measure(policy, reference, tok, rows) -> list[dict]:
    """Для каждой тройки: лог-вероятности под policy и ручной loss DPO относительно reference."""
    policy.eval()
    reference.eval()
    out = []
    for row in rows:
        pi_c = completion_logprob(policy, tok, row["prompt"], row["chosen"])
        pi_r = completion_logprob(policy, tok, row["prompt"], row["rejected"])
        ref_c = completion_logprob(reference, tok, row["prompt"], row["chosen"])
        ref_r = completion_logprob(reference, tok, row["prompt"], row["rejected"])
        diff = (pi_c - ref_c) - (pi_r - ref_r)
        loss = -F.logsigmoid(torch.tensor(BETA * diff)).item()
        out.append({"chosen": pi_c, "rejected": pi_r, "margin": pi_c - pi_r, "loss": loss})
    return out


def main() -> int:
    print(f"версии: python {sys.version.split()[0]}, torch {torch.__version__}, "
          f"transformers {transformers.__version__}, trl {trl.__version__}, "
          f"datasets {datasets.__version__}")

    tok = AutoTokenizer.from_pretrained(MODEL)
    # У GPT-2 нет pad-токена, а батчи разной длины надо выравнивать.
    tok.pad_token = tok.eos_token

    # Две загрузки одних весов: policy учится, reference остаётся точкой отсчёта.
    policy = AutoModelForCausalLM.from_pretrained(MODEL)
    reference = AutoModelForCausalLM.from_pretrained(MODEL)
    policy.config.pad_token_id = tok.pad_token_id
    reference.config.pad_token_id = tok.pad_token_id

    n_params = sum(p.numel() for p in policy.parameters())
    n_bytes = sum(p.numel() * p.element_size() for p in policy.parameters())
    print(f"модель: {MODEL}, параметров: {n_params / 1e6:.1f} млн, "
          f"веса одной копии в памяти: {human_size(n_bytes)}, копий две (policy и reference)")

    rows = TRIPLES + [HELD_OUT]
    before = measure(policy, reference, tok, rows)

    train_ds = Dataset.from_list(TRIPLES)
    args = DPOConfig(
        output_dir="/tmp/dpo_out",
        beta=BETA,                 # сила привязки к reference под сигмоидой
        loss_type="sigmoid",       # исходный вариант функции потерь DPO
        per_device_train_batch_size=4,
        max_steps=MAX_STEPS,
        learning_rate=5e-5,
        lr_scheduler_type="constant",
        logging_steps=5,
        save_strategy="no",
        report_to="none",
        use_cpu=True,
        dataloader_pin_memory=False,
        disable_tqdm=True,
        seed=42,
    )

    # Имя аргумента для токенизатора менялось между версиями TRL: пробуем новое, затем старое.
    common = dict(model=policy, ref_model=reference, args=args, train_dataset=train_ds)
    try:
        trainer = DPOTrainer(processing_class=tok, **common)
        print("DPOTrainer создан с аргументом processing_class")
    except TypeError as e:
        print(f"processing_class не принят ({e}); пробуем аргумент tokenizer")
        trainer = DPOTrainer(tokenizer=tok, **common)
        print("DPOTrainer создан с аргументом tokenizer")

    print(f"обучение: троек {train_ds.num_rows}, шагов {MAX_STEPS}, batch 4, beta {BETA}, CPU")
    result = trainer.train()

    # Loss из журнала тренера: ожидаемая точка старта около ln 2, когда policy ещё равна reference.
    print(f"ln 2 = {math.log(2):.4f}")
    print("шаг | loss из журнала DPOTrainer")
    for rec in trainer.state.log_history:
        if "loss" in rec:
            print(f"{rec.get('step', 0):>3} | {rec['loss']:.4f}")
    print(f"средний loss за обучение: {result.training_loss:.4f}")
    print(f"время обучения: {result.metrics.get('train_runtime', float('nan')):.1f} с")

    after = measure(policy, reference, tok, rows)

    # margin = log pi(chosen) - log pi(rejected) под policy; DPO должен его увеличивать.
    print("тройка    | chosen до | chosen после | rejected до | rejected после | margin до | margin после")
    for i, (b, a) in enumerate(zip(before, after)):
        label = f"train {i}" if i < len(TRIPLES) else "held-out"
        print(f"{label:<9} | {b['chosen']:>9.2f} | {a['chosen']:>12.2f} | {b['rejected']:>11.2f} | "
              f"{a['rejected']:>14.2f} | {b['margin']:>9.2f} | {a['margin']:>12.2f}")

    n = len(TRIPLES)
    loss_before = sum(r["loss"] for r in before[:n]) / n
    loss_after = sum(r["loss"] for r in after[:n]) / n
    grew = sum(1 for b, a in zip(before[:n], after[:n]) if a["margin"] > b["margin"])
    print(f"ручной loss DPO по обучающим тройкам: до {loss_before:.4f}, после {loss_after:.4f}")
    print(f"margin вырос на {grew} из {n} обучающих троек")
    print(f"held-out: margin до {before[-1]['margin']:.2f}, после {after[-1]['margin']:.2f} "
          f"(одна тройка, это иллюстрация, а не оценка качества)")

    # Демо считается прошедшим, если обучение сдвинуло policy в сторону chosen.
    return 0 if loss_after < loss_before else 1


if __name__ == "__main__":
    sys.exit(main())
