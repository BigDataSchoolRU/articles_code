# tpch_common.py: duckdb==2.0.1, pyspark==4.2.1. Помощники демо, написаны для этой статьи, не из документации.
import json
import os
import re
import shutil
import statistics
import sys
from pathlib import Path

TABLES = ["customer", "lineitem", "nation", "orders", "part", "partsupp", "region", "supplier"]
DATA_DIR = Path("data/tpch_sf1")
QUERIES_JSON = Path("data/queries.json")
ANSWERS_JSON = Path("data/answers.json")
RESULTS_DIR = Path("results")
# Контрольная выдача PRAGMA tpch(4) на SF 1 (из брифа), порядок по o_orderpriority
Q4_EXPECTED = [10594, 10476, 10410, 10556, 10487]
# Одинаковые ресурсы для обоих движков
THREADS = 4
MEM_GB = 4
WARM_REPEATS = 3


def fmt_size(n):
    """Читаемый размер, шаг 1024."""
    if n < 1024:
        return f"{n} Б"
    val = float(n)
    for unit in ("КБ", "МБ", "ГБ", "ТБ"):
        val /= 1024
        if val < 1024 or unit == "ТБ":
            return f"{val:.2f} {unit}"


def clean(msg):
    """Убираем из текста ошибки пути и PID, длину не режем."""
    msg = re.sub(r"(/home|/root|/usr|/opt|/tmp)[^\s'\"]*", "<путь>", str(msg))
    msg = re.sub(r"(?i)\bpid[ =:]*\d+", "pid <скрыт>", msg)
    return msg


def fail(msg):
    print(f"ОШИБКА: {clean(msg)}")
    sys.exit(1)


def need_java():
    """Spark требует JVM; нет Java, значит демо падает с причиной."""
    jh = os.environ.get("JAVA_HOME")
    if shutil.which("java") is None and not (jh and Path(jh, "bin", "java").exists()):
        fail("нет Java в PATH и JAVA_HOME: PySpark 4.x требует JDK 17 или новее")


def need_data():
    for t in TABLES:
        if not any((DATA_DIR / t).glob("*.parquet")):
            fail(f"нет Parquet для {t} в {DATA_DIR}/{t}: сначала запустите 01_generate_parquet.py")
    if not QUERIES_JSON.exists() or not ANSWERS_JSON.exists():
        fail("нет data/queries.json или data/answers.json: сначала запустите 01_generate_parquet.py")


def load_queries():
    raw = json.loads(QUERIES_JSON.read_text(encoding="utf-8"))
    return {int(k): v for k, v in sorted(raw.items(), key=lambda kv: int(kv[0]))}


def load_answers():
    raw = json.loads(ANSWERS_JSON.read_text(encoding="utf-8"))
    return {int(k): v for k, v in raw.items()}


def split_statements(sql):
    return [s.strip() for s in sql.split(";") if s.strip()]


def _cell_eq(a, b):
    sb = b.strip()
    try:
        fa, fb = float(a), float(sb)
    except (TypeError, ValueError):
        return str(a).strip() == sb
    return abs(fa - fb) <= max(0.011, 1e-4 * abs(fb))


def compare_answer(rows, answer_text):
    """Сверка с tpch_answers(): число строк и значения с допуском на округление эталона."""
    lines = [ln for ln in answer_text.strip().splitlines() if ln.strip()]
    if len(lines) == len(rows) + 1:
        lines = lines[1:]  # первая строка эталона это заголовок
    if len(lines) != len(rows):
        return False, f"строк {len(rows)}, в эталоне {len(lines)}"
    for i, (row, line) in enumerate(zip(rows, lines)):
        cells = line.split("|")
        if len(cells) != len(row):
            return False, f"строка {i}: столбцов {len(row)}, в эталоне {len(cells)}"
        for a, b in zip(row, cells):
            if not _cell_eq(a, b):
                return False, f"строка {i}: {a!r} против {b.strip()!r}"
    return True, ""


def median(xs):
    return statistics.median(xs)


def _proc_status(pid):
    out = {}
    try:
        for ln in Path(f"/proc/{pid}/status").read_text().splitlines():
            k, _, v = ln.partition(":")
            out[k] = v.strip()
    except OSError:
        pass
    return out


def _kb(v):
    try:
        return int(v.split()[0]) * 1024
    except (ValueError, IndexError, AttributeError):
        return 0


def peak_rss_self():
    """Пик RSS текущего процесса (VmHWM), байты. Только Linux."""
    return _kb(_proc_status(os.getpid()).get("VmHWM"))


def peak_rss_children():
    """Максимальный VmHWM среди прямых дочерних процессов (JVM Spark), байты."""
    me = str(os.getpid())
    best = 0
    for p in Path("/proc").iterdir():
        if not p.name.isdigit():
            continue
        st = _proc_status(p.name)
        if st.get("PPid") == me:
            best = max(best, _kb(st.get("VmHWM")))
    return best


def save_json(name, obj):
    RESULTS_DIR.mkdir(exist_ok=True)
    (RESULTS_DIR / name).write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def load_json(name):
    p = RESULTS_DIR / name
    if not p.exists():
        fail(f"нет results/{name}: сначала запустите предыдущие демо")
    return json.loads(p.read_text(encoding="utf-8"))


def make_spark(shuffle_partitions=8):
    """SparkSession local[4], память драйвера и shuffle.partitions заданы явно."""
    # без этого JVM пишет в stderr имя хоста и адрес
    os.environ["SPARK_LOCAL_IP"] = "127.0.0.1"
    from pyspark.sql import SparkSession
    spark = (
        SparkSession.builder.master(f"local[{THREADS}]")
        .appName("tpch_sf1")
        .config("spark.driver.memory", f"{MEM_GB}g")
        .config("spark.driver.bindAddress", "127.0.0.1")
        .config("spark.driver.host", "127.0.0.1")
        .config("spark.sql.shuffle.partitions", str(shuffle_partitions))
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.ui.enabled", "false")
        .config("spark.local.dir", "tmp_spark")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def register_spark_views(spark):
    for t in TABLES:
        spark.read.parquet(str(DATA_DIR / t)).createOrReplaceTempView(t)


def run_spark_query(spark, sql):
    """Выполняет текст запроса из tpch_queries(). Возвращает (строки, список правок синтаксиса)."""
    fixes = []
    rows = None
    for stmt in split_statements(sql):
        low = stmt.lower()
        if re.match(r"create\s+view", low):
            # Spark не даёт постоянное представление над временными: переписываем в temp view
            stmt = re.sub(r"(?i)^create\s+view", "create or replace temporary view", stmt)
            fixes.append("create view -> create or replace temporary view")
        if low.startswith(("select", "with")):
            rows = [tuple(r) for r in spark.sql(stmt).collect()]
        else:
            spark.sql(stmt)
    return rows, fixes
