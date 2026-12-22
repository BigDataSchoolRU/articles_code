# pytest==8.4.2: запуск pytest подпроцессом тем же интерпретатором; написано для статьи
import os
import re
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent


def run_pytest(args, cwd=None):
    """Запускает pytest, возвращает (код, очищенный вывод). Пути заменяются на '.'."""
    work = Path.cwd()
    # Пустой ini в рабочей копии фиксирует rootdir и отсекает чужие конфиги
    cfg = work / "pytest_cfg"
    cfg.mkdir(exist_ok=True)
    (cfg / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    env = dict(os.environ)
    env["PYTHONPATH"] = str(BASE)  # чтобы тесты видели пакет harness
    env["PYTHONDONTWRITEBYTECODE"] = "1"  # снимок кода только для чтения
    cmd = [sys.executable, "-m", "pytest", "-q", "-rA", "--tb=short",
           "-p", "no:cacheprovider", "-c", str(cfg / "pytest.ini"), *args]
    p = subprocess.run(cmd, cwd=cwd or work, env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True)
    out = p.stdout
    for root in sorted({str(BASE), str(work)}, key=len, reverse=True):
        out = out.replace(root, ".")
    out = out.replace(str(Path(sys.executable).parent), "<bin>")
    return p.returncode, out


def counts(out):
    """Возвращает (passed, failed) из итоговой строки pytest."""
    p = re.search(r"(\d+) passed", out)
    f = re.search(r"(\d+) failed", out)
    return (int(p.group(1)) if p else 0, int(f.group(1)) if f else 0)
