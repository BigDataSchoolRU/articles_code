# clickhouse-connect 0.8.18, ClickHouse 26.8.62.8: байты на диске для LZ4, ZSTD(1), ZSTD(3), Delta/Gorilla и LowCardinality, по codec.mdx
import time
from chlib import client, table

c = client()
N = 10_000_000
SRC = (f"SELECT toDateTime('2026-01-01 00:00:00') + number AS ts, number * 3 AS counter, "
       f"round(20 + sin(number / 1000) * 5, 2) AS metric, "
       f"arrayElement(['moscow','spb','kazan','omsk','tver','perm','ufa','sochi'], number % 8 + 1) AS city "
       f"FROM numbers({N})")

# варианты: один кодек на все колонки, специализированные кодеки и LowCardinality
variants = {
    "lz4": ("CODEC(LZ4)",) * 4 + ("String",),
    "zstd1": ("CODEC(ZSTD(1))",) * 4 + ("String",),
    "zstd3": ("CODEC(ZSTD(3))",) * 4 + ("String",),
    "special": ("CODEC(DoubleDelta, ZSTD(1))", "CODEC(Delta, ZSTD(1))", "CODEC(Gorilla, ZSTD(1))", "CODEC(ZSTD(1))", "String"),
    "lowcard": ("CODEC(ZSTD(1))",) * 4 + ("LowCardinality(String)",),
}
summary = []
for name, (cts, cc, cm, ccity, tcity) in variants.items():
    t = f"codec_{name}"
    c.command(f"DROP TABLE IF EXISTS {t} SYNC")
    c.command(f"CREATE TABLE {t} (ts DateTime {cts}, counter UInt64 {cc}, metric Float64 {cm}, city {tcity} {ccity}) "
              f"ENGINE = MergeTree ORDER BY ts")
    t0 = time.perf_counter()
    c.command(f"INSERT INTO {t} {SRC}")
    dt = time.perf_counter() - t0
    c.command(f"OPTIMIZE TABLE {t} FINAL")
    rows = c.query(f"SELECT name, data_compressed_bytes, data_uncompressed_bytes, "
                   f"round(data_uncompressed_bytes / data_compressed_bytes, 2) FROM system.columns "
                   f"WHERE database=currentDatabase() AND table='{t}' ORDER BY name").result_rows
    print(f"\n== {t}: вставка {N} строк за {dt:.2f} с")
    table(rows, ["column", "compressed", "uncompressed", "ratio"])
    total = sum(r[1] for r in rows)
    summary.append((t, total, f"{dt:.2f}"))

print("\n== итог: сжатые байты всей таблицы")
table(summary, ["table", "compressed_bytes", "insert_s"])
