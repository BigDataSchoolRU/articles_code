# MLflow 3.1.1 (образ ghcr.io/mlflow/mlflow:v3.1.1). Происхождение: проверено прогоном на стенде 2026-12-18.
"""Путь промпта через MLflow Prompt Registry: регистрация, алиас, откат.

LLM здесь не вызывается и ключи API не нужны: показываем, как версия шаблона
попадает в приложение, а не ответ модели.
"""
import os
import re
import sys

import mlflow

TRACKING_URI = os.environ.get("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000")
PROMPT_NAME = "support_reply"
ALIAS = "production"

# Реестр промптов живёт на Tracking Server, клиент ходит к нему по REST.
mlflow.set_tracking_uri(TRACKING_URI)

problems = []


def check(condition, message):
    """Копим расхождения с ожиданием и не падаем на первом."""
    if not condition:
        problems.append(message)
        print(f"ОЖИДАНИЕ НЕ СОВПАЛО: {message}")


def template_variables(template):
    """Переменные шаблона: MLflow размечает их двойными фигурными скобками."""
    return sorted(set(re.findall(r"{{\s*(\w+)\s*}}", template)))


def render_for_app(question, tone):
    """Код 'приложения'. Он знает только имя промпта и алиас, номера версии в нём нет."""
    prompt = mlflow.genai.load_prompt(f"prompts:/{PROMPT_NAME}@{ALIAS}")
    text = prompt.format(question=question, tone=tone)
    return int(prompt.version), text


print(f"mlflow (клиент) {mlflow.__version__}, tracking uri {TRACKING_URI}")

# --- Блок 1. Регистрация шаблона и вторая версия -------------------------------
# Версия неизменяема: повторная регистрация под тем же именем создаёт новую версию,
# старая остаётся в реестре как есть.
print("\n== 1. Регистрация шаблона и вторая версия ==")

TEMPLATE_A = "Ответь на вопрос клиента. Тон: {{tone}}.\nВопрос: {{question}}"
TEMPLATE_B = (
    "Ответь на вопрос клиента. Тон: {{tone}}.\n"
    "Если данных для ответа не хватает, скажи об этом прямо.\n"
    "Вопрос: {{question}}"
)

first = mlflow.genai.register_prompt(
    name=PROMPT_NAME,
    template=TEMPLATE_A,
    commit_message="базовый шаблон ответа поддержки",
)
second = mlflow.genai.register_prompt(
    name=PROMPT_NAME,
    template=TEMPLATE_B,
    commit_message="добавлено правило про нехватку данных",
)

# Номера версий берём из ответа реестра, а не хардкодим:
# на непустом реестре это будут не 1 и 2.
v_old, v_new = int(first.version), int(second.version)
print(f"зарегистрированы версии: {v_old} и {v_new}")
print(f"переменные версии {v_old}: {template_variables(first.template)}")
print(f"переменные версии {v_new}: {template_variables(second.template)}")
check(v_new == v_old + 1, f"вторая версия должна идти следом за первой, получили {v_old} и {v_new}")

# Старая версия по-прежнему читается по номеру и не изменилась.
reloaded = mlflow.genai.load_prompt(f"prompts:/{PROMPT_NAME}/{v_old}")
check(reloaded.template == TEMPLATE_A, f"шаблон версии {v_old} изменился после регистрации новой версии")
print(f"версия {v_old} после регистрации версии {v_new} не изменилась: {reloaded.template == TEMPLATE_A}")

# --- Блок 2. Алиас и загрузка из приложения ------------------------------------
# Алиас это изменяемый указатель на версию. Приложение читает промпт по алиасу,
# поэтому выкладка новой версии не требует релиза кода.
print("\n== 2. Алиас и загрузка промпта из приложения ==")

mlflow.genai.set_prompt_alias(name=PROMPT_NAME, alias=ALIAS, version=v_new)
print(f"алиас '{ALIAS}' -> версия {v_new}")

loaded_version, text = render_for_app("Как вернуть заказ?", "вежливый")
print(f"приложение получило версию: {loaded_version}")
print("текст после подстановки переменных:")
print(text)
check(loaded_version == v_new, f"по алиасу ждали версию {v_new}, пришла {loaded_version}")
check("{{" not in text, "в тексте остались неподставленные переменные")

# --- Блок 3. Откат алиаса ------------------------------------------------------
# Откат это перестановка указателя на прежнюю версию. Функция render_for_app
# вызывается та же, код приложения не меняется.
print("\n== 3. Откат алиаса на предыдущую версию ==")

mlflow.genai.set_prompt_alias(name=PROMPT_NAME, alias=ALIAS, version=v_old)
print(f"алиас '{ALIAS}' -> версия {v_old}")

loaded_version, text = render_for_app("Как вернуть заказ?", "вежливый")
print(f"приложение получило версию: {loaded_version}")
print("текст после подстановки переменных:")
print(text)
# Если здесь пришла старая привязка, значит между реестром и приложением есть
# клиентский кэш: откат дойдёт до рантайма только после его истечения.
check(
    loaded_version == v_old,
    f"после отката ждали версию {v_old}, пришла {loaded_version} (возможен клиентский кэш)",
)

print()
if problems:
    print(f"ИТОГ: расхождений {len(problems)}")
    sys.exit(1)
print("ИТОГ: все проверки прошли")
