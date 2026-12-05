# Пин: python 3.12.16, sdv==2.2.0, прогнано на стенде 2026-12-06; имена API сверены с исходником sdv 2.2.0
"""Минимальный конвейер synthetic data на SDV:
реальная таблица -> метаданные -> синтезатор -> сэмплирование -> оценка.
"""
import sdv
import pandas as pd
from sdv.datasets.demo import download_demo
from sdv.metadata import Metadata
from sdv.single_table import GaussianCopulaSynthesizer
from sdv.evaluation import evaluate_quality, run_diagnostic

# Показываем таблицы целиком, без «...» вместо столбцов
pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 20)

print(f"sdv {sdv.__version__}, pandas {pd.__version__}")

# 1. Загружаем демонстрационную таблицу (скачивается из публичного хранилища SDV)
# В SDV 2.x таблицы ходят словарём {имя таблицы: DataFrame}: так их отдаёт download_demo,
# так их принимают fit и оценка и так возвращает sample
tables, _demo_metadata = download_demo(
    modality="single_table", dataset_name="fake_hotel_guests"
)
real_df = next(iter(tables.values()))
real_data = {"guests": real_df}
print(f"Реальная таблица: {real_df.shape[0]} строк, {real_df.shape[1]} столбцов")

# 2. Определяем метаданные автоматически: типы столбцов, ключ, PII-поля
metadata = Metadata.detect_from_dataframes(data=real_data, infer_keys="primary_only")
table_meta = metadata.to_dict()["tables"]["guests"]
print(f"Первичный ключ: {table_meta.get('primary_key')}")
print("Типы столбцов (sdtype):")
for name, col in table_meta["columns"].items():
    pii = ", PII" if col.get("pii") else ""
    print(f"  {name}: {col['sdtype']}{pii}")

# 3. Обучаем базовый синтезатор: маргинальные распределения + гауссова копула для связей
synthesizer = GaussianCopulaSynthesizer(metadata)
synthesizer.fit(real_data)

# 4. Сэмплируем новые строки: это не копии, а выборка из выученного распределения
synthetic_data = synthesizer.sample(num_rows=len(real_df))
synth_df = synthetic_data["guests"]
print("Первые строки реальной таблицы:")
print(real_df.head(3))
print("Первые строки синтетики:")
print(synth_df.head(3))

# 5. Диагностика: валидность структуры (диапазоны, типы, ключи)
diagnostic = run_diagnostic(real_data, synthetic_data, metadata, verbose=False)
print(f"Diagnostic score: {diagnostic.get_score():.3f}")

# 6. Качество: насколько совпадают распределения столбцов и попарные связи
quality = evaluate_quality(real_data, synthetic_data, metadata, verbose=False)
print(f"Quality score: {quality.get_score():.3f}")
print(quality.get_properties())

# 7. Грубая проверка утечки: сколько синтетических строк дословно повторяют реальные
#    (без первичного ключа, который генерируется заново)
cols = [c for c in real_df.columns if c != "guest_email"]
copies = synth_df[cols].merge(real_df[cols].drop_duplicates(), how="inner")
print(f"Точных копий реальных строк: {len(copies)} из {len(synth_df)}")

# 8. Логика между столбцами: GaussianCopula не знает правила «выезд не раньше заезда»,
#    пока его не задали ограничением, поэтому часть строк его нарушает
fmt = "%d %b %Y"
def bad_dates(df):
    checkin = pd.to_datetime(df["checkin_date"], format=fmt)
    checkout = pd.to_datetime(df["checkout_date"], format=fmt)
    return int((checkout < checkin).sum())
print(f"Выезд раньше заезда: реальные {bad_dates(real_df)}, синтетика {bad_dates(synth_df)} из {len(synth_df)}")

# 9. Утечка через отдельный столбец: категориальный столбец сэмплируется из реальных значений,
#    поэтому настоящие адреса переезжают в синтетику как есть
real_addr = set(real_df["billing_address"])
leaked = synth_df["billing_address"].isin(real_addr).sum()
print(f"Адресов из реальной таблицы в синтетике: {leaked} из {len(synth_df)}")
