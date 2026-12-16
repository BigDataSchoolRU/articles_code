# Python 3.10+, только стандартная библиотека. Происхождение: учебная модель механизма, написана под прогон selfcheck.sh; это не формат и не вывод GitHub Spec Kit или Kiro, их версии в брифе не установлены.
"""Точка проверки между спецификацией и задачами.

В Spec Driven Development задачи для агента выводятся из спецификации.
Здесь показан сам механизм в минимальном виде: у каждого требования есть
идентификатор, каждая задача ссылается на требования, а проверка перед
написанием кода ищет расхождения в обе стороны.
Формат разметки условный, придуман для демо.
"""
import re
import sys

# Спецификация: первичный артефакт. Её пишет и утверждает человек.
SPEC = """\
# Спецификация: дедупликация событий

## Требования
- R1: Из записей с одинаковым event_id в выводе остаётся одна.
- R2: Из дубликатов остаётся запись с наибольшим ts.
- R3: Запись без event_id не отбрасывается и не склеивается с другими.
- R4: Вывод отсортирован по возрастанию ts.
"""

# Первый вариант задач от агента: с типичными расхождениями.
TASKS_DRAFT = """\
# Задачи, черновик
- T1 [R1] Свернуть записи по event_id.
- T2 [R2] При свёртке выбирать запись с максимальным ts.
- T3 [] Добавить кэш просмотренных event_id во внешнем хранилище.
- T4 [R7] Писать отброшенные записи в отдельную таблицу.
"""

# Вариант после возврата на доработку.
TASKS_FIXED = """\
# Задачи, после правки
- T1 [R1] Свернуть записи по event_id.
- T2 [R2] При свёртке выбирать запись с максимальным ts.
- T3 [R3] Пропускать записи без event_id мимо свёртки.
- T4 [R4, R2] Отсортировать вывод по ts и проверить выбор по ts.
"""

REQ_RE = re.compile(r"^- (R\d+): (.+)$", re.M)
TASK_RE = re.compile(r"^- (T\d+) \[([^\]]*)\] (.+)$", re.M)


def parse_requirements(text):
    """Достаём требования: идентификатор -> формулировка."""
    return dict(REQ_RE.findall(text))


def parse_tasks(text):
    """Достаём задачи: идентификатор, список ссылок на требования, название."""
    tasks = []
    for task_id, refs, title in TASK_RE.findall(text):
        ref_list = [r.strip() for r in refs.split(",") if r.strip()]
        tasks.append((task_id, ref_list, title))
    return tasks


def check_gate(requirements, tasks):
    """Возвращает список находок. Пустой список означает, что точка проверки пройдена."""
    findings = []
    covered = set()
    for task_id, refs, _title in tasks:
        # Задача без ссылки: работа, которую спецификация не заказывала.
        if not refs:
            findings.append(f"{task_id}: задача без ссылки на требование")
        for ref in refs:
            if ref in requirements:
                covered.add(ref)
            else:
                # Ссылка в никуда: агент придумал требование.
                findings.append(f"{task_id}: ссылка на {ref}, такого требования в спецификации нет")
    # Обратное направление: требование, до которого план не дошёл.
    for req_id in requirements:
        if req_id not in covered:
            findings.append(f"{req_id}: требование не покрыто ни одной задачей")
    return findings


def report(label, requirements, tasks_text):
    tasks = parse_tasks(tasks_text)
    findings = check_gate(requirements, tasks)
    print(f"--- {label}: задач {len(tasks)}, требований {len(requirements)}")
    for task_id, refs, title in tasks:
        print(f"  {task_id} -> {', '.join(refs) if refs else 'нет ссылок'} | {title}")
    if findings:
        print(f"  находок: {len(findings)}")
        for finding in findings:
            print(f"    {finding}")
        print("  точка проверки: ЗАКРЫТА, задачи возвращаются на доработку")
    else:
        print("  находок: 0")
        print("  точка проверки: ОТКРЫТА, можно переходить к коду")
    return findings


def main():
    requirements = parse_requirements(SPEC)
    print("Требования из спецификации:")
    for req_id, text in requirements.items():
        print(f"  {req_id}: {text}")

    draft_findings = report("черновик", requirements, TASKS_DRAFT)
    fixed_findings = report("после правки", requirements, TASKS_FIXED)

    # Демо считается успешным, если проверка поймала расхождения в черновике
    # и пропустила исправленный вариант.
    ok = bool(draft_findings) and not fixed_findings
    print(f"ИТОГ: {'OK' if ok else 'НЕОЖИДАННЫЙ РЕЗУЛЬТАТ'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
