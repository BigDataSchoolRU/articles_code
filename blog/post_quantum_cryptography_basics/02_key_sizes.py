# Python 3.13, stdlib; OpenSSL 3.5.x из контейнера (версия со стенда). Написан по брифу, не прогнан.
# Сценарий: ключи X25519, ML-KEM-768, Ed25519, ML-DSA-65, SLH-DSA (128s и 128f), размеры и время.
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import container  # noqa: E402

container.wait_ready()
out = container.run_script("measure_keys.py")

# Достаём JSON с числами и сохраняем в рабочий каталог для диаграммы
line = next((l for l in out.splitlines() if l.startswith("JSON:")), None)
if line is None:
    print("ошибка: в выводе стенда нет строки JSON")
    sys.exit(1)
data = json.loads(line[5:])
Path("data").mkdir(exist_ok=True)
Path("data/sizes.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
print("записано data/sizes.json")
