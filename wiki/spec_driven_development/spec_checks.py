# Python 3.10+, только стандартная библиотека. Происхождение: учебная модель механизма, написана под прогон selfcheck.sh; это не формат и не вывод GitHub Spec Kit или Kiro, их версии в брифе не установлены.
"""Критерии приёмки из спецификации как исполняемая проверка кода.

Спецификация содержит требования и примеры «вход -> ожидаемый выход».
Примеры читаются прямо из текста спецификации и прогоняются по двум
реализациям: написанной по короткому промпту «убери дубликаты» и
написанной по спецификации. Обе реализации написаны вручную для демо,
LLM здесь не вызывается. Формат разметки условный.
"""
import json
import re
import sys

# Спецификация: требования и критерии приёмки в одном документе.
# Строка критерия: идентификатор | требование | вход (JSON) | ожидаемый выход (JSON).
SPEC = """\
# Спецификация: дедупликация событий

## Требования
- R1: Из записей с одинаковым event_id в выводе остаётся одна.
- R2: Из дубликатов остаётся запись с наибольшим ts.
- R3: Запись без event_id не отбрасывается и не склеивается с другими.
- R4: Вывод отсортирован по возрастанию ts.

## Критерии приёмки
AC1 | R1 | [{"id":"a","ts":1,"v":"x"},{"id":"a","ts":1,"v":"x"},{"id":"b","ts":2,"v":"y"}] | [{"id":"a","ts":1,"v":"x"},{"id":"b","ts":2,"v":"y"}]
AC2 | R2 | [{"id":"a","ts":1,"v":"old"},{"id":"a","ts":5,"v":"new"}] | [{"id":"a","ts":5,"v":"new"}]
AC3 | R2 | [{"id":"a","ts":5,"v":"new"},{"id":"a","ts":1,"v":"old"}] | [{"id":"a","ts":5,"v":"new"}]
AC4 | R3 | [{"id":null,"ts":1,"v":"p"},{"id":null,"ts":2,"v":"q"}] | [{"id":null,"ts":1,"v":"p"},{"id":null,"ts":2,"v":"q"}]
AC5 | R4 | [{"id":"b","ts":3,"v":"y"},{"id":"a","ts":1,"v":"x"}] | [{"id":"a","ts":1,"v":"x"},{"id":"b","ts":3,"v":"y"}]
"""

REQ_RE = re.compile(r"^- (R\d+): (.+)$", re.M)
AC_RE = re.compile(r"^(AC\d+) \| (R\d+) \| (.+) \| (.+)$", re.M)


def parse_spec(text):
    """Достаём из текста спецификации требования и критерии приёмки."""
    requirements = dict(REQ_RE.findall(text))
    criteria = []
    for ac_id, req_id, raw_input, raw_expected in AC_RE.findall(text):
        criteria.append((ac_id, req_id, json.loads(raw_input), json.loads(raw_expected)))
    return requirements, criteria


def dedup_on_the_fly(rows):
    """Реализация по промпту «убери дубликаты по id»: оставляет первую встреченную запись."""
    seen = set()
    out = []
    for row in rows:
        if row["id"] in seen:
            continue
        seen.add(row["id"])
        out.append(row)
    return out


def dedup_by_spec(rows):
    """Реализация по спецификации: R1 и R2 через выбор по ts, R3 через обход свёртки, R4 через сортировку."""
    best = {}
    without_id = []
    for row in rows:
        if row["id"] is None:
            without_id.append(row)  # R3: записи без идентификатора не сворачиваем
            continue
        current = best.get(row["id"])
        if current is None or row["ts"] > current["ts"]:
            best[row["id"]] = row  # R1 и R2: одна запись на id, с наибольшим ts
    return sorted(list(best.values()) + without_id, key=lambda r: r["ts"])  # R4


def run_criteria(func, criteria):
    """Прогоняем реализацию по критериям. Возвращает словарь: критерий -> прошёл или нет."""
    results = {}
    for ac_id, _req_id, rows, expected in criteria:
        # Копируем вход, чтобы одна реализация не испортила данные другой.
        actual = func([dict(r) for r in rows])
        results[ac_id] = actual == expected
    return results


def main():
    requirements, criteria = parse_spec(SPEC)
    print(f"В спецификации требований: {len(requirements)}, критериев приёмки: {len(criteria)}")

    # Требование без критерия нельзя проверить, это дыра в самой спецификации.
    covered = {req_id for _ac, req_id, _i, _e in criteria}
    uncovered = [req_id for req_id in requirements if req_id not in covered]
    print(f"Требования без критерия: {', '.join(uncovered) if uncovered else 'нет'}")

    fly = run_criteria(dedup_on_the_fly, criteria)
    spec = run_criteria(dedup_by_spec, criteria)

    print("Критерий | требование | на лету | по спецификации")
    for ac_id, req_id, _rows, _expected in criteria:
        fly_mark = "PASS" if fly[ac_id] else "FAIL"
        spec_mark = "PASS" if spec[ac_id] else "FAIL"
        print(f"{ac_id} | {req_id} | {fly_mark} | {spec_mark}")

    total = len(criteria)
    fly_passed = sum(fly.values())
    spec_passed = sum(spec.values())
    print(f"на лету: {fly_passed} из {total}")
    print(f"по спецификации: {spec_passed} из {total}")

    # Какие требования нарушила реализация «на лету».
    broken = sorted({req_id for ac_id, req_id, _i, _e in criteria if not fly[ac_id]})
    for req_id in broken:
        print(f"нарушено в реализации на лету: {req_id}: {requirements[req_id]}")

    # Демо успешно, если критерии поймали расхождение у первой реализации
    # и полностью прошли у второй.
    ok = total > 0 and not uncovered and fly_passed < total and spec_passed == total
    print(f"ИТОГ: {'OK' if ok else 'НЕОЖИДАННЫЙ РЕЗУЛЬТАТ'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
