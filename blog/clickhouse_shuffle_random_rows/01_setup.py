# Версии: ClickHouse 26.8.62.8 (из брифа), requests==2.32.3. Скрипт написан для статьи, не из документации.
# Сценарий: ждём сервис, создаём таблицу MergeTree и заливаем данные INSERT SELECT FROM numbers().
import sys

from lib import ch

N = 20_000_000


def main():
    ch.wait_ready()
    print("версия сервера:", ch.run("SELECT version()").strip())
    ch.run(f"DROP TABLE IF EXISTS {ch.TABLE}")
    ch.run(
        f"CREATE TABLE {ch.TABLE} (id UInt64, user_id UInt32, amount Float64, payload String) "
        "ENGINE = MergeTree ORDER BY id"
    )
    # Данные детерминированы: все колонки считаются от number
    ch.run(
        f"INSERT INTO {ch.TABLE} SELECT number, toUInt32(cityHash64(number) % 1000000), "
        "(cityHash64(number, 1) % 100000) / 100, "
        "concat('row-', toString(number), '-', hex(cityHash64(number))) "
        f"FROM numbers({N})"
    )
    ch.run("OPTIMIZE TABLE " + ch.TABLE + " FINAL")
    cnt = ch.rows(f"SELECT count() FROM {ch.TABLE}")[0][0]
    parts = ch.rows(
        "SELECT count(), sum(bytes_on_disk) FROM system.parts "
        f"WHERE table = '{ch.TABLE}' AND active"
    )[0]
    print(f"строк в {ch.TABLE}: {cnt}")
    print(f"активных кусков: {parts[0]}, на диске: {ch.fmt_bytes(parts[1])}")
    if int(cnt) != N:
        print(f"ошибка: ожидали {N} строк")
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ch.CHError as e:
        print(f"ошибка ClickHouse: {e}")
        sys.exit(1)
