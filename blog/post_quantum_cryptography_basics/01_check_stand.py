# Python 3.12.3 на хосте стенда, stdlib; OpenSSL из контейнера python:3.13.9-slim-trixie (версию печатает стенд).
# Сценарий: убедиться, что стенд поднят, версия OpenSSL >= 3.5, нужные алгоритмы доступны.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import container  # noqa: E402

# Ждём готовности контейнера (внутри ставится openssl)
container.wait_ready()
container.run_script("check_version.py")
