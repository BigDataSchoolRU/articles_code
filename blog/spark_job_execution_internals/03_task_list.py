# requests==2.32.5, apache/spark:4.2.1; граничный случай: задачи самой широкой стадии, пустые партиции с AQE и без
import sys

from lib.common import find_apps, summarize, task_stats

apps = find_apps()
for mode in ("off", "on"):
    app_id = apps[f"job_aqe_{mode}"]
    done = summarize(app_id)["done"]
    if not done:
        sys.exit(f"нет завершённых стадий у job_aqe_{mode}")
    # берём только стадии, которые читали shuffle: у стадии чтения источника таких записей нет
    readers = [s for s in done if s["shuffleReadBytes"] > 0]
    if not readers:
        sys.exit(f"нет стадий с чтением shuffle у job_aqe_{mode}")
    widest = max(readers, key=lambda s: s["numTasks"])
    n, empty, med = task_stats(app_id, widest)
    print(
        f"AQE {mode}: самая широкая стадия с чтением shuffle {widest['stageId']}, задач {n}, "
        f"из них с нулём прочитанных записей shuffle {empty}, медиана executorRunTime {med} мс"
    )
