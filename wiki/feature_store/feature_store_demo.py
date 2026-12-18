# Feast: пин feast==0.49.0 в requirements.txt. Происхождение кода: написан под прогон, не скопирован из документации, фактическую версию печатает сам скрипт. Происхождение: проверено прогоном на стенде 2026-12-18.
"""Сквозной пример Feature Store на Feast в локальном режиме.

Одно определение признаков (feature view) даёт два пути чтения:
  * offline: исторические значения на момент события (point-in-time join) для обучения;
  * online: последнее значение по ключу сущности для инференса.

Сервисов нет: реестр лежит в локальном файле registry.db (сериализованный protobuf),
online store в файле SQLite, offline store читает parquet-файл.
"""
import math
import os
import platform
import shutil
import sys
from datetime import datetime, timedelta, timezone
from importlib.metadata import version
from pathlib import Path

# Отключаем телеметрию, если установленная версия Feast её поддерживает
os.environ.setdefault("FEAST_USAGE", "False")

import pandas as pd
from feast import Entity, FeatureStore, FeatureView, Field, FileSource, ValueType
from feast.types import Float32, Int64

HERE = Path(__file__).resolve().parent
REPO = HERE / "feature_repo"      # рабочий каталог демо, пересоздаётся при каждом запуске
DATA = REPO / "data"
FEATURES = ["driver_stats:conv_rate", "driver_stats:trips_today"]


def human(num_bytes: int) -> str:
    """Размер в читаемых единицах с шагом 1024."""
    size = float(num_bytes)
    for unit in ("Б", "КБ", "МБ", "ГБ"):
        if size < 1024 or unit == "ГБ":
            return f"{int(size)} {unit}" if unit == "Б" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} ГБ"


def same(actual, expected) -> bool:
    """Сравнение с допуском: признак хранится как Float32, пропуск может прийти как None или NaN."""
    actual_missing = actual is None or (isinstance(actual, float) and math.isnan(actual))
    expected_missing = expected is None or (isinstance(expected, float) and math.isnan(expected))
    if actual_missing or expected_missing:
        return actual_missing and expected_missing
    return abs(float(actual) - float(expected)) < 1e-4


def main() -> int:
    failures = 0
    print(f"python {platform.python_version()} | feast {version('feast')} | pandas {pd.__version__}")

    # ---------- Подготовка: исходные данные и конфигурация репозитория ----------
    shutil.rmtree(REPO, ignore_errors=True)
    DATA.mkdir(parents=True)

    now = datetime.now(timezone.utc)
    # base это полночь вчерашнего дня по UTC: все события демо уже в прошлом,
    # а свежие значения признаков моложе ttl = 2 дня
    base = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=1)

    def at(hours: float = 0, days: float = 0) -> pd.Timestamp:
        return pd.Timestamp(base + timedelta(hours=hours, days=days))

    # Журнал значений признаков: у одного водителя несколько версий во времени
    source_df = pd.DataFrame(
        [
            (1001, at(10), 0.10, 3),
            (1001, at(12), 0.20, 5),
            (1001, at(14), 0.30, 8),
            (1002, at(10), 0.50, 1),
            (1002, at(13), 0.60, 4),
            (1003, at(days=-5), 0.90, 7),   # единственная запись, старше ttl
        ],
        columns=["driver_id", "event_timestamp", "conv_rate", "trips_today"],
    )
    source_df["conv_rate"] = source_df["conv_rate"].astype("float32")
    parquet_path = DATA / "driver_stats.parquet"
    source_df.to_parquet(parquet_path, index=False)

    # Конфигурация локального режима: реестр в локальном файле (protobuf), online store в SQLite
    (REPO / "feature_store.yaml").write_text(
        "project: feature_store_demo\n"
        "provider: local\n"
        "registry: data/registry.db\n"
        "online_store:\n"
        "  type: sqlite\n"
        "  path: data/online_store.db\n",
        encoding="utf-8",
    )

    print("\n=== Исходные данные (offline-источник) ===")
    print(f"base (UTC) = {base.isoformat()}")
    print(source_df.to_string(index=False))
    print(f"файл {parquet_path.name}: {human(parquet_path.stat().st_size)}, строк {len(source_df)}")

    # ---------- Шаг 1. Определение сущности и feature view ----------
    driver = Entity(name="driver", join_keys=["driver_id"], value_type=ValueType.INT64)
    source = FileSource(
        name="driver_stats_source",
        path=str(parquet_path),
        timestamp_field="event_timestamp",
    )
    driver_stats = FeatureView(
        name="driver_stats",
        entities=[driver],
        ttl=timedelta(days=2),   # значение старше двух дней относительно момента запроса не подставляется
        schema=[
            Field(name="conv_rate", dtype=Float32),
            Field(name="trips_today", dtype=Int64),
        ],
        online=True,
        source=source,
    )

    # ---------- Шаг 2. Регистрация определений в реестре ----------
    store = FeatureStore(repo_path=str(REPO))
    store.apply([driver, driver_stats])
    print("\n=== Шаг 2. Реестр после apply ===")
    print("сущности:", [e.name for e in store.list_entities()])
    for fv in store.list_feature_views():
        print(f"feature view: {fv.name}, признаки: {[f.name for f in fv.features]}, ttl: {fv.ttl}")

    # ---------- Шаг 3. Исторические признаки: point-in-time join ----------
    # entity_df это «скелет» обучающей выборки: ключ сущности и момент события.
    # Колонка expected_conv_rate служебная: ожидание по механизму, сверяется с фактом ниже.
    entity_df = pd.DataFrame(
        [
            (1001, at(9), float("nan"), "раньше первой записи"),
            (1001, at(11), 0.10, "между 10:00 и 12:00"),
            (1001, at(13), 0.20, "между 12:00 и 14:00"),
            (1002, at(15), 0.60, "после последней записи"),
            (1003, at(12), float("nan"), "запись старше ttl"),
        ],
        columns=["driver_id", "event_timestamp", "expected_conv_rate", "case"],
    )
    training_df = (
        store.get_historical_features(entity_df=entity_df, features=FEATURES)
        .to_df()
        .sort_values(["driver_id", "event_timestamp"])
        .reset_index(drop=True)
    )
    print("\n=== Шаг 3. get_historical_features (обучающая выборка) ===")
    print(training_df.to_string(index=False))

    if "expected_conv_rate" not in training_df.columns:
        print("РАСХОЖДЕНИЕ: служебная колонка expected_conv_rate не дошла до результата, сверка невозможна")
        failures += 1
    else:
        for row in training_df.itertuples(index=False):
            ok = same(row.conv_rate, row.expected_conv_rate)
            failures += 0 if ok else 1
            print(
                f"{'OK' if ok else 'РАСХОЖДЕНИЕ'}: driver_id={row.driver_id} "
                f"ожидали {row.expected_conv_rate}, получили {row.conv_rate}"
            )

    # ---------- Шаг 4. Материализация в online store ----------
    # Из offline-источника в online store уходит последнее значение по каждому ключу за окно
    store.materialize(start_date=base - timedelta(days=6), end_date=now)
    print("\n=== Шаг 4. Материализация выполнена ===")
    for name in ("registry.db", "online_store.db"):
        path = DATA / name
        if path.exists():
            print(f"файл {name}: {human(path.stat().st_size)}")
        else:
            print(f"файл {name}: не найден")

    # ---------- Шаг 5. Чтение онлайн-признаков по ключу сущности ----------
    online = store.get_online_features(
        features=FEATURES,
        entity_rows=[{"driver_id": 1001}, {"driver_id": 1002}, {"driver_id": 1003}, {"driver_id": 9999}],
    ).to_dict()
    print("\n=== Шаг 5. get_online_features (инференс) ===")
    for key, values in online.items():
        print(f"{key}: {values}")

    # Online отдаёт последнее значение, а не значение на момент события.
    # 1003 (запись старше ttl) не сверяем: поведение фиксируем по факту вывода.
    by_id = dict(zip(online.get("driver_id", []), online.get("conv_rate", [])))
    for driver_id, expected in ((1001, 0.30), (1002, 0.60), (9999, None)):
        actual = by_id.get(driver_id)
        ok = same(actual, expected)
        failures += 0 if ok else 1
        print(f"{'OK' if ok else 'РАСХОЖДЕНИЕ'}: driver_id={driver_id} ожидали {expected}, получили {actual}")
    print(f"без сверки: driver_id=1003 (старше ttl) online вернул conv_rate={by_id.get(1003)}")

    print(f"\nИтог: расхождений {failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
