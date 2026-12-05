# Пин: python:3.12.16-slim, sdv==2.2.0, torch==2.15.0 с CPU-индекса PyTorch; прогнано на стенде 2026-12-06
FROM python:3.12.16-slim

WORKDIR /app

# torch ставим заранее с CPU-индекса: sdv тянет ctgan, а ctgan тянет torch,
# и с PyPI по умолчанию приезжает сборка с CUDA на несколько гигабайт
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.15.0

# Остальные зависимости на этапе сборки, чтобы запуск скрипта не ходил в PyPI
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
