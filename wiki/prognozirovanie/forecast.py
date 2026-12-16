# statsmodels из requirements.txt (версия фиксируется по факту установки, печатается ниже); Python 3.12. Происхождение: код написан по документации statsmodels (STLForecast, ThetaModel), результаты получены только в прогоне стенда. Данные синтетические.
import warnings

import numpy as np
import pandas as pd
import statsmodels
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.forecasting.stl import STLForecast
from statsmodels.tsa.forecasting.theta import ThetaModel

warnings.filterwarnings("ignore")

print("statsmodels", statsmodels.__version__, "| pandas", pd.__version__, "| numpy", np.__version__)

# 1. Синтетический месячный ряд: тренд + годовая сезонность + шум.
# Индекс DatetimeIndex с явной частотой MS, это требование моделей к ряду.
rng = np.random.default_rng(42)
idx = pd.date_range("2014-01-01", periods=132, freq="MS")
t = np.arange(len(idx))
y = pd.Series(100 + 0.8 * t + 12 * np.sin(2 * np.pi * t / 12) + rng.normal(0, 2, len(idx)), index=idx)
print("частота индекса:", y.index.freq, "| точек:", len(y))

# 2. Что бывает без регулярного индекса: с пропущенной датой частота не выводится.
broken = y.drop(y.index[50])
print("infer_freq с пропуском:", pd.infer_freq(broken.index))
fixed = broken.asfreq("MS").interpolate()  # возвращаем сетку и заполняем дыру
print("infer_freq после asfreq:", pd.infer_freq(fixed.index))

# 3. Горизонт: последние 12 точек откладываем как тест, модель их не видит.
h = 12
train, test = y.iloc[:-h], y.iloc[-h:]
print("train:", train.index[0].date(), "..", train.index[-1].date(), "| test:", test.index[0].date(), "..", test.index[-1].date())

# 4. STLForecast: STL убирает сезонность, ARIMA прогнозирует остаток, сезонность возвращается.
stl_res = STLForecast(train, ARIMA, model_kwargs=dict(order=(1, 1, 0), trend="t"), period=12).fit()
stl_fc = stl_res.forecast(h)  # fit на истории, forecast на горизонт h шагов

# 5. Theta: классический метод, подгоняется под один этот ряд.
theta_res = ThetaModel(train, period=12).fit()
theta_fc = theta_res.forecast(h)
theta_pi = theta_res.prediction_intervals(h, alpha=0.05)  # 95% интервал

# 6. Базовая линия: сезонный наивный прогноз, повтор значений года назад.
naive_fc = pd.Series(train.iloc[-12:].to_numpy(), index=test.index)


def mae(actual, pred):
    return float(np.mean(np.abs(actual.to_numpy() - np.asarray(pred))))


print("\nПрогноз на горизонте (первые 3 точки):")
print(pd.DataFrame({"факт": test, "stl_arima": stl_fc, "theta": theta_fc}).head(3).round(2).to_string())
print("\nTheta, 95% интервал (первые 3 точки):")
print(theta_pi.head(3).round(2).to_string())

# 7. Оценка качества только по отложенной части.
print("\nMAE на отложенных", h, "точках:")
results = {"seasonal_naive": mae(test, naive_fc), "stl_arima": mae(test, stl_fc), "theta": mae(test, theta_fc)}
for name, val in sorted(results.items(), key=lambda kv: kv[1]):
    print(f"  {name:15s} {val:.2f}")
