# Пин: Python 3.12.8, torch 2.5.1 (CPU), transformers 4.46.3, модель distilgpt2 с Hugging Face Hub. Происхождение: код написан под прогон на стенде, на момент написания не запускался; цифры в статью берутся только из run_output.txt.
"""Часть 2. Как награда и KL-штраф складываются в целевую функцию шага политики.

Цель шага RLHF на одном промпте x и сэмплированном ответе y:
    J = E[ r(x, y) - beta * (log pi(y|x) - log pi_ref(y|x)) ]
pi это обучаемая политика, pi_ref это замороженная копия исходной модели.
Второе слагаемое в среднем равно KL(pi || pi_ref) и не даёт политике уйти далеко.

Упрощения, о которых надо помнить:
  * вместо PPO здесь одношаговый REINFORCE с базовой линией, без клиппинга и без критика;
  * вместо обученной модели награды стоит прозрачная заглушка: доля «длинных слов»
    среди сгенерированных токенов. Её легко «взломать», и на этом виден смысл KL-штрафа;
  * качество текста не оценивается, смотрим только на динамику награды и KL.
Скрипт делает два одинаковых прогона: beta = 0 и beta > 0.
"""
import copy
import os
import sys

import torch
import torch.nn.functional as F

MODEL_NAME = os.environ.get("MODEL_NAME", "distilgpt2")
PROMPT = "The best way to learn data engineering is"
BATCH = 16          # ответов на промпт за шаг
NEW_TOKENS = 12     # длина ответа в токенах
STEPS = 30
LR = 1e-4
BETAS = (0.0, 0.2)


def human_size(n_bytes: float) -> str:
    """Размер в читаемых единицах с шагом 1024."""
    size = float(n_bytes)
    for unit in ("Б", "КБ", "МБ", "ГБ"):
        if size < 1024 or unit == "ГБ":
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} ГБ"


try:
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    base = AutoModelForCausalLM.from_pretrained(MODEL_NAME)
except Exception as exc:  # нет сети или хаба: честно падаем с причиной
    print(f"не удалось загрузить {MODEL_NAME} с Hugging Face Hub: {type(exc).__name__}: {exc}")
    sys.exit(2)

n_bytes = sum(p.numel() * p.element_size() for p in base.parameters())
print(f"torch {torch.__version__}, transformers {transformers.__version__}")
print(f"модель {MODEL_NAME}: веса в памяти {human_size(n_bytes)}")

# Замороженная исходная модель: точка отсчёта для KL
ref = copy.deepcopy(base).eval()
for p in ref.parameters():
    p.requires_grad_(False)

# Заглушка награды: токен «хороший», если это слово с пробелом в начале и длиной от 6 букв
vocab_size = base.config.vocab_size
tokens = tokenizer.convert_ids_to_tokens(list(range(len(tokenizer))))
good = torch.zeros(vocab_size, dtype=torch.bool)
for i, t in enumerate(tokens[:vocab_size]):
    good[i] = t.startswith("Ġ") and t[1:].isalpha() and len(t) - 1 >= 6
print(f"«хороших» токенов в словаре: {int(good.sum())} из {vocab_size} ({good.float().mean().item():.1%})")

prompt_ids = tokenizer(PROMPT, return_tensors="pt").input_ids
P = prompt_ids.shape[1]


def run(beta: float) -> dict:
    torch.manual_seed(0)
    # eval() выключает dropout, градиенты при этом считаются как обычно
    policy = copy.deepcopy(base).eval()
    opt = torch.optim.Adam(policy.parameters(), lr=LR)
    history = []
    print(f"--- beta = {beta} ---")
    for step in range(STEPS):
        # 1. Политика сэмплирует ответы из полного распределения (без top-k, без градиента)
        with torch.no_grad():
            ids = prompt_ids.repeat(BATCH, 1)
            for _ in range(NEW_TOKENS):
                probs = F.softmax(policy(ids).logits[:, -1], dim=-1)
                ids = torch.cat([ids, torch.multinomial(probs, 1)], dim=1)
        gen = ids[:, P:]

        # 2. Лог-вероятности тех же токенов у политики (с градиентом) и у исходной модели
        logp_pi_all = F.log_softmax(policy(ids).logits[:, P - 1:-1], dim=-1)
        with torch.no_grad():
            logp_ref_all = F.log_softmax(ref(ids).logits[:, P - 1:-1], dim=-1)
        logp_pi = logp_pi_all.gather(-1, gen.unsqueeze(-1)).squeeze(-1).sum(1)
        logp_ref = logp_ref_all.gather(-1, gen.unsqueeze(-1)).squeeze(-1).sum(1)

        # 3. Награда за ответ и штраф за уход от исходной модели складываются в один скаляр
        reward = good[gen].float().mean(1)
        log_ratio = (logp_pi - logp_ref).detach()
        total = reward - beta * log_ratio

        # 4. Шаг политики: REINFORCE с базовой линией (среднее по батчу)
        advantage = total - total.mean()
        loss = -(advantage * logp_pi).mean()
        opt.zero_grad()
        loss.backward()
        opt.step()

        # Точный KL(pi || pi_ref) по полным распределениям вдоль сэмплированных ответов,
        # сумма по позициям ответа, среднее по батчу. Только для отчёта.
        with torch.no_grad():
            kl = (logp_pi_all.exp() * (logp_pi_all - logp_ref_all)).sum(-1).sum(1).mean().item()
        history.append((reward.mean().item(), kl))
        if step % 5 == 0 or step == STEPS - 1:
            print(f"  шаг {step:2d} | награда={reward.mean().item():.3f} | KL={kl:.3f} нат | цель={total.mean().item():+.3f}")

    sample = tokenizer.decode(gen[0]).replace("\n", " ")
    print(f"  пример ответа после обучения: {sample!r}")
    first, last = history[:5], history[-5:]
    return {
        "beta": beta,
        "reward_start": sum(r for r, _ in first) / len(first),
        "reward_end": sum(r for r, _ in last) / len(last),
        "kl_end": sum(k for _, k in last) / len(last),
    }


results = [run(beta) for beta in BETAS]

print("итог (среднее по первым и последним 5 шагам):")
for r in results:
    print(f"  beta={r['beta']:<4} | награда {r['reward_start']:.3f} -> {r['reward_end']:.3f} | KL в конце {r['kl_end']:.3f} нат")
