# Python 3.12 stdlib, скрипт уровня 3 навыка csvprofile, прогнано на стенде 2026-12-04
"""Профиль CSV: строки, пустые, уникальные, мин/макс по колонкам.

Агент запускает этот файл через bash. В его контекст попадает только вывод,
сам код в контекст не читается.
"""
import csv
import sys
from pathlib import Path

# доля пустых, выше которой колонка помечается
NULL_SHARE_FLAG = 0.2


def as_number(value: str):
    """Число или None, если значение не число."""
    try:
        return float(value)
    except ValueError:
        return None


def profile(path: Path) -> None:
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        print(f"ИТОГ: {path.name} пустой")
        return

    columns = list(rows[0].keys())
    total = len(rows)
    flagged = []

    print(f"{'колонка':<14}{'пустых':>8}{'уник.':>8}  {'мин':<12}{'макс':<12}метка")
    for col in columns:
        values = [r[col].strip() for r in rows]
        filled = [v for v in values if v]
        nulls = total - len(filled)
        distinct = len(set(filled))
        numbers = [n for n in map(as_number, filled) if n is not None]
        # мин и макс по числам, если они есть, иначе по строкам
        if numbers:
            lo, hi = f"{min(numbers):g}", f"{max(numbers):g}"
        else:
            lo, hi = (min(filled), max(filled)) if filled else ("", "")

        marks = []
        if nulls / total > NULL_SHARE_FLAG:
            marks.append("пустые")
        # первая колонка считается ключом, повторы в ней это дубли
        if col == columns[0] and distinct < len(filled):
            marks.append("дубли ключа")
        if filled and 0 < len(numbers) < len(filled):
            marks.append("смесь типов")
        if numbers and min(numbers) < 0 and col in ("amount", "qty", "price"):
            marks.append("отрицательные")
        mark = ("! " + ", ".join(marks)) if marks else ""
        if marks:
            flagged.append(col)
        print(f"{col:<14}{nulls:>8}{distinct:>8}  {lo[:11]:<12}{hi[:11]:<12}{mark}")

    print(f"ИТОГ: {path.name}, строк {total}, колонок {len(columns)}, "
          f"с пометкой {len(flagged)}: {', '.join(flagged) or 'нет'}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("использование: python3 scripts/profile.py <файл.csv>")
    profile(Path(sys.argv[1]))
