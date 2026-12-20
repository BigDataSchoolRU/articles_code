# MLflow 3.1.0 на python:3.11.10-slim-bookworm · версии по памяти. Драйвер psycopg2 нужен для backend store в PostgreSQL. Происхождение: проверено прогоном на стенде 2026-12-20.
FROM python:3.11.10-slim-bookworm

# Сервер и драйвер PostgreSQL: без psycopg2 mlflow server не откроет postgresql:// URI
RUN pip install --no-cache-dir mlflow==3.1.0 psycopg2-binary==2.9.10

EXPOSE 5000
