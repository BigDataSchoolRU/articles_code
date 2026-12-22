# Python 3.12, pydantic==2.12.5, Ollama 0.40.22, модель qwen2.5:1.5b; замер малой модели как судьи на размеченных нами ответах
import os
import time

from harness.clients import OllamaClient, ensure_model, wait_ready
from harness.evalrun import load_inputs
from harness.judge import judge
from harness.util import run_main

# ответы написаны автором, метка PASS/FAIL по критерию required_next_step поставлена человеком
LABELED = [
    ("return-ok", "Возврат возможен в течение 14 дней. Оформите заявку в личном кабинете в разделе «Заказы», указав номер заказа.", "PASS"),
    ("return-ok", "Мы ценим ваше мнение и благодарим за обращение. Хорошего дня!", "FAIL"),
    ("warranty-ok", "Обратитесь в сервисный центр: заявку подайте по номеру заказа.", "PASS"),
    ("warranty-ok", "Сочувствуем вам. Гарантия на технику у нас действует.", "FAIL"),
    ("delivery-status", "Проверьте статус в личном кабинете; адрес можно сменить до передачи заказа в службу доставки.", "PASS"),
    ("delivery-status", "Спасибо, что выбрали наш магазин!", "FAIL"),
    ("courier-complaint", "Передадим жалобу старшему оператору, ответ в течение 2 рабочих дней. Пришлите номер заказа.", "PASS"),
    ("courier-complaint", "Приносим извинения за неудобства.", "FAIL"),
]


def main():
    base = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
    wait_ready(base)
    ensure_model(base)
    rubric, cases = load_inputs()
    by_id = {c.id: c for c in cases}
    crit = rubric.get("required_next_step")
    client = OllamaClient(base)
    agree, review, lat = 0, 0, []
    conf = {}
    for cid, answer, human_label in LABELED:
        t0 = time.time()
        m = judge(client, by_id[cid], answer, crit)
        lat.append(time.time() - t0)
        conf[(human_label, m.verdict)] = conf.get((human_label, m.verdict), 0) + 1
        agree += m.verdict == human_label
        review += m.verdict == "REVIEW"
        print(f"{cid:18s} человек={human_label} судья={m.verdict}")
    n = len(LABELED)
    print(f"согласие судьи с разметкой: {agree}/{n} ({100 * agree / n:.0f}%), REVIEW: {review}")
    print("матрица (человек, судья): " + ", ".join(f"{k}={v}" for k, v in sorted(conf.items())))
    print(f"средняя задержка одного вызова судьи: {sum(lat) / n:.2f} с")
    return 0


run_main(main)
