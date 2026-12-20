# requests==2.32.5, apache/spark:4.2.1; читает те же данные из history server и сверяет с живым REST API
import json
import sys
from pathlib import Path

from lib.common import find_apps, fmt_size, summarize

apps = find_apps()
print("history server видит приложения:", ", ".join(sorted(apps)))

rows = []
bad = False
for mode in ("off", "on"):
    s = summarize(apps[f"job_aqe_{mode}"])
    live = json.loads(Path(f"results_{mode}.json").read_text())
    same = all(s[k] == live[k] for k in ("jobs", "stages_complete", "stages_skipped", "tasks", "shuffle_read", "shuffle_write"))
    bad |= not same
    rows.append((mode, s, same))

print("| AQE | jobs | stages | skipped | tasks | shuffle read | shuffle write | совпало с live |")
print("|---|---|---|---|---|---|---|---|")
for mode, s, same in rows:
    print(
        f"| {mode} | {s['jobs']} | {s['stages_complete']} | {s['stages_skipped']} | {s['tasks']} | "
        f"{fmt_size(s['shuffle_read'])} | {fmt_size(s['shuffle_write'])} | {'да' if same else 'нет'} |"
    )
if bad:
    sys.exit("данные history server расходятся с живым REST API")
if rows[0][1]["tasks"] <= rows[1][1]["tasks"]:
    print("наблюдение: с AQE задач не меньше, чем без него (ожидали меньше)")
