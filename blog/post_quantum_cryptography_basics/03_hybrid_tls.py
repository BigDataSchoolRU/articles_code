# Python 3.12.3 на хосте стенда, stdlib; OpenSSL 3.5.4 из контейнера (версия со стенда).
# Сценарий: локальное TLS 1.3 рукопожатие с X25519MLKEM768, классикой и несовпадением групп.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import container  # noqa: E402

container.wait_ready()
container.run_script("hybrid_tls.py")
