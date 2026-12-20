# requests==2.32.5, apache/spark:4.2.1; запускает задание PySpark local в контейнере дважды: AQE off и on
import json
import sys
import time
from pathlib import Path

from lib.common import dc

# ждём готовности контейнера spark
for _ in range(30):
    if dc("exec", "-T", "spark", "true", check=False).returncode == 0:
        break
    time.sleep(2)
else:
    sys.exit("контейнер spark не готов за 60 с")

for mode in ("off", "on"):
    print(f"=== прогон AQE {mode} ===")
    p = dc(
        "exec", "-T", "spark", "/opt/spark/bin/spark-submit",
        "--master", "local[4]", "--driver-memory", "2g", "/jobs/job.py", mode,
        check=False,
    )
    # stderr склеен с stdout; логи Spark фильтруем, оставляем вывод задания
    lines = p.stdout.splitlines()
    if p.returncode != 0:
        sys.exit(f"задание AQE {mode} упало rc={p.returncode}: {p.stdout[-3000:]}")
    res = None
    for line in lines:
        if line.startswith("RESULT "):
            res = json.loads(line[7:])
        elif not line.startswith(("WARNING", "Warning", "WARN", "Setting default", "To adjust", "Using Spark", "Picked up")):
            print(line)
    if res is None:
        sys.exit("задание не вывело строку RESULT")
    # результат живого REST API сохраняем в текущий каталог для сверки с history server
    Path(f"results_{mode}.json").write_text(json.dumps(res))
    print(f"сохранено: results_{mode}.json")
