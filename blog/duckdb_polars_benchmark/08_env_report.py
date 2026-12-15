# duckdb==2.0.0 polars==2.1.0; написано для статьи: характеристики стенда и версии пакетов
import os
import sys
import platform
from pathlib import Path
from importlib import metadata

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from bench.common import THREADS, duckdb, pl, main_guard  # noqa: E402


def main():
    print(f"python3 {platform.python_version()}, {platform.system()} {platform.machine()}")
    model = "неизвестно"
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():
        for line in cpuinfo.read_text().splitlines():
            if line.startswith("model name"):
                model = line.split(":", 1)[1].strip()
                break
    print(f"CPU: {model}, логических ядер {os.cpu_count()}")
    try:
        ram = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
        print(f"RAM: {ram / 2**30:.1f} GiB")
    except (ValueError, OSError):
        print("RAM: не удалось определить")
    print(f"потоков в бенчмарке: {THREADS}; polars thread_pool_size={pl.thread_pool_size()}")
    print(f"duckdb {duckdb.__version__}, polars {pl.__version__}")
    print("pip freeze:")
    for d in sorted(metadata.distributions(), key=lambda d: (d.metadata["Name"] or "").lower()):
        print(f"  {d.metadata['Name']}=={d.version}")


if __name__ == "__main__":
    main_guard(main)
