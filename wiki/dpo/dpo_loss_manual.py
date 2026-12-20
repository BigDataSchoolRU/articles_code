# Пин: python 3.11.9, torch==2.5.1, transformers==4.46.3, модель openai-community/gpt2. Происхождение: проверено прогоном на стенде 2026-12-20.
"""Функция потерь DPO вручную на PyTorch для одной тройки prompt / chosen / rejected.

loss = -log sigmoid( beta * [ (log pi(chosen|x) - log pi_ref(chosen|x))
                            - (log pi(rejected|x) - log pi_ref(rejected|x)) ] )

pi это обучаемая модель (policy), pi_ref это её замороженная копия (reference).
"""
import math
import sys

import torch
import torch.nn.functional as F
import transformers
from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL = "openai-community/gpt2"
BETA = 0.1

PROMPT = "Question: What does SQL stand for?\nAnswer:"
CHOSEN = " Structured Query Language."
REJECTED = " Well, that is a great question, and there are many ways to look at it."


def human_size(n: int) -> str:
    """Размер в читаемых единицах с шагом 1024."""
    x, i, units = float(n), 0, ["байт", "КБ", "МБ", "ГБ"]
    while x >= 1024 and i < len(units) - 1:
        x /= 1024
        i += 1
    return f"{int(x)} {units[0]}" if i == 0 else f"{x:.1f} {units[i]}"


def completion_logprob(model, tok, prompt: str, completion: str) -> torch.Tensor:
    """Сумма лог-вероятностей токенов ответа при условии prompt: log p(completion | prompt)."""
    # Последовательность: BOS + prompt + completion + EOS. Токены prompt в сумму не входят.
    prompt_ids = [tok.bos_token_id] + tok(prompt, add_special_tokens=False)["input_ids"]
    comp_ids = tok(completion, add_special_tokens=False)["input_ids"] + [tok.eos_token_id]
    ids = torch.tensor([prompt_ids + comp_ids])
    logits = model(input_ids=ids).logits  # [1, T, V]
    # Позиция t предсказывает токен t+1, поэтому логиты сдвинуты относительно целей на один.
    logp = torch.log_softmax(logits[0, :-1], dim=-1)
    token_logp = logp.gather(1, ids[0, 1:].unsqueeze(1)).squeeze(1)
    return token_logp[len(prompt_ids) - 1:].sum()


def dpo_loss(pi_c, pi_r, ref_c, ref_r, beta: float) -> tuple[torch.Tensor, torch.Tensor]:
    """Возвращает (loss, разность лог-отношений)."""
    diff = (pi_c - ref_c) - (pi_r - ref_r)
    return -F.logsigmoid(beta * diff), diff


def main() -> int:
    torch.manual_seed(42)
    print(f"версии: python {sys.version.split()[0]}, torch {torch.__version__}, "
          f"transformers {transformers.__version__}")

    tok = AutoTokenizer.from_pretrained(MODEL)
    # policy и reference стартуют с одних и тех же весов; reference заморожена навсегда.
    policy = AutoModelForCausalLM.from_pretrained(MODEL)
    reference = AutoModelForCausalLM.from_pretrained(MODEL)
    # eval() выключает dropout, чтобы расчёт был детерминированным; градиенты при этом считаются.
    policy.eval()
    reference.eval()
    for p in reference.parameters():
        p.requires_grad_(False)

    n_params = sum(p.numel() for p in policy.parameters())
    n_bytes = sum(p.numel() * p.element_size() for p in policy.parameters())
    print(f"модель: {MODEL}, параметров: {n_params / 1e6:.1f} млн, веса в памяти: {human_size(n_bytes)}")

    # Reference считается один раз: её лог-вероятности от шага к шагу не меняются.
    with torch.no_grad():
        ref_c = completion_logprob(reference, tok, PROMPT, CHOSEN)
        ref_r = completion_logprob(reference, tok, PROMPT, REJECTED)
    print(f"reference: log p(chosen) = {ref_c.item():.4f}, log p(rejected) = {ref_r.item():.4f}")

    # Шаг 0: policy равна reference, оба лог-отношения нулевые, loss = ln 2 при любом beta.
    pi_c = completion_logprob(policy, tok, PROMPT, CHOSEN)
    pi_r = completion_logprob(policy, tok, PROMPT, REJECTED)
    loss, diff = dpo_loss(pi_c, pi_r, ref_c, ref_r, BETA)
    print(f"policy:    log p(chosen) = {pi_c.item():.4f}, log p(rejected) = {pi_r.item():.4f}")
    print(f"лог-отношение chosen   = {(pi_c - ref_c).item():.4f}")
    print(f"лог-отношение rejected = {(pi_r - ref_r).item():.4f}")
    print(f"разность лог-отношений = {diff.item():.4f}")
    print(f"loss на шаге 0 = {loss.item():.4f}, ln 2 = {math.log(2):.4f}")
    start_ok = abs(loss.item() - math.log(2)) < 1e-4
    print(f"loss на старте равен ln 2: {start_ok}")
    loss0 = loss.item()

    # Несколько шагов градиента по policy на этой одной тройке: видно, куда толкает loss.
    opt = torch.optim.AdamW(policy.parameters(), lr=1e-5)
    print("шаг | log pi(chosen) | log pi(rejected) | разность лог-отношений | loss")
    for step in range(1, 4):
        opt.zero_grad()
        loss.backward()
        opt.step()
        pi_c = completion_logprob(policy, tok, PROMPT, CHOSEN)
        pi_r = completion_logprob(policy, tok, PROMPT, REJECTED)
        loss, diff = dpo_loss(pi_c, pi_r, ref_c, ref_r, BETA)
        print(f"{step:>3} | {pi_c.item():>14.4f} | {pi_r.item():>16.4f} | "
              f"{diff.item():>22.4f} | {loss.item():.4f}")
    print(f"loss снизился относительно шага 0: {loss.item() < loss0}")

    # Роль beta: та же разность лог-отношений, разный масштаб под сигмоидой.
    d = diff.item()
    print(f"loss при разности лог-отношений {d:.4f} и разных beta:")
    for beta in (0.05, 0.1, 0.5, 1.0):
        value = -F.logsigmoid(torch.tensor(beta * d)).item()
        print(f"  beta = {beta:<4} loss = {value:.4f}")

    return 0 if start_ok else 1


if __name__ == "__main__":
    sys.exit(main())
