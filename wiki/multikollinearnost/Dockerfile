# Пины: python:3.12.7-slim, numpy 1.26.4, pandas 2.2.3, scipy 1.14.1, statsmodels 0.14.4, scikit-learn 1.5.2. Версии выбраны при подготовке демо.
FROM python:3.12.7-slim

# Фиксируем версии библиотек, чтобы результаты VIF и важностей воспроизводились
RUN pip install --no-cache-dir \
    numpy==1.26.4 \
    pandas==2.2.3 \
    scipy==1.14.1 \
    statsmodels==0.14.4 \
    scikit-learn==1.5.2

WORKDIR /app
COPY vif_condition_number.py permutation_importance_clusters.py /app/

# Контейнер просто живёт, демо запускаются через docker compose exec
CMD ["sleep", "infinity"]
