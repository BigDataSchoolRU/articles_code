# clickhouse-connect 0.8.18: общий помощник демо, написан для статьи clickhouse_cost_optimization
import re
import sys
import time

import clickhouse_connect


def clean(text: str) -> str:
    # убираем пути к домашнему каталогу и интерпретатору, длину сообщения не режем
    text = re.sub(r"/(home|root)/[^\s'\"]*", "<path>", str(text))
    text = re.sub(r"/usr/(local/)?bin/python[0-9.]*", "<python>", text)
    return text


def client(timeout: int = 120):
    # ждём готовности ClickHouse на 127.0.0.1:8123
    last = None
    for _ in range(timeout):
        try:
            c = clickhouse_connect.get_client(host="127.0.0.1", port=8123, username="default",
                                              send_receive_timeout=600)
            c.command("SELECT 1")
            return c
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1)
    print("ClickHouse недоступен на 127.0.0.1:8123:", clean(last))
    sys.exit(2)


def table(rows, headers):
    widths = [max(len(str(h)), *(len(str(r[i])) for r in rows)) if rows else len(str(h)) for i, h in enumerate(headers)]
    print("  ".join(str(h).ljust(w) for h, w in zip(headers, widths)))
    for r in rows:
        print("  ".join(str(v).ljust(w) for v, w in zip(r, widths)))
