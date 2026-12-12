# dbt-core 1.11.2 + dbt-duckdb 1.10.0; помощник демо, написан для статьи, пин на стенде не подтверждён
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parent.parent / "shop"
WORK = Path("work")

# dbt вызываем тем же интерпретатором, что и демо, через click-группу dbt
DBT_CODE = "import sys; from dbt.cli.main import cli; sys.exit(cli())"


def _clean(text):
    # убираем абсолютные пути и путь интерпретатора, адреса не трогаем
    for p in (str(Path.cwd().resolve()), str(Path.home()), sys.executable):
        text = text.replace(p, ".")
    return text


def setup(name):
    """Копия dbt-проекта в work/<name>, исходники не трогаем."""
    dst = WORK / name
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(TEMPLATE, dst, ignore=shutil.ignore_patterns("target", "*.duckdb*", "logs"))
    print(f"проект скопирован в {dst.as_posix()}")
    return dst


def dbt(proj, *args):
    env = dict(os.environ)
    env.update(DBT_PROFILES_DIR=".", DBT_USE_COLORS="false",
               DBT_SEND_ANONYMOUS_USAGE_STATS="false", DBT_PARTIAL_PARSE="false")
    print("$ dbt " + " ".join(args))
    t0 = time.perf_counter()
    p = subprocess.run([sys.executable, "-c", DBT_CODE, *args], cwd=proj, env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    dt = time.perf_counter() - t0
    out = _clean(p.stdout)
    print(out.rstrip())
    print(f"-> rc={p.returncode}, {dt:.2f} с (замер стенда)")
    return p.returncode, out, dt


def need(cond, msg):
    if not cond:
        print(f"ОШИБКА: {msg}")
        sys.exit(1)
    print(f"OK: {msg}")


def prod_baseline(proj):
    """Production-прогон и сохранение manifest.json в prod-artifacts/."""
    rc, _, dt = dbt(proj, "build", "--target", "prod")
    need(rc == 0, "dbt build --target prod прошёл")
    art = proj / "prod-artifacts"
    art.mkdir(exist_ok=True)
    shutil.copy(proj / "target" / "manifest.json", art / "manifest.json")
    print(f"manifest.json сохранён в {(art / 'manifest.json').as_posix()}")
    return dt


def modify_int(proj):
    f = proj / "models" / "int" / "int_orders_enriched.sql"
    f.write_text(f.read_text().replace("o.amount as amount",
                 "o.amount as amount,\n    round(o.amount * 0.2, 2) as vat"))
    print(f"изменена модель {f.relative_to(proj).as_posix()}: добавлена колонка vat")


def ls_names(out):
    return {l.strip() for l in out.splitlines() if re.fullmatch(r"[a-z_0-9.]+", l.strip() or "-")}


def compiled(proj, model, folder):
    return (proj / "target" / "compiled" / "shop" / "models" / folder / f"{model}.sql").read_text()
