# clickhouse-connect 0.8.18, ClickHouse 26.8.62.8: проверка версии сервера и storage policy, демо для clickhouse_cost_optimization
import sys
from chlib import client, table

c = client()
ver = c.command("SELECT version()")
print("version():", ver)
# политики hot_cold и s3_only и их тома из config/storage.xml
policies = c.query("SELECT policy_name, volume_name, disks, max_data_part_size, move_factor FROM system.storage_policies "
                   "WHERE policy_name IN ('hot_cold','s3_only') ORDER BY policy_name, volume_priority").result_rows
table(policies, ["policy", "volume", "disks", "max_part_bytes", "move_factor"])
disks = c.query("SELECT name, type, cache_path FROM system.disks ORDER BY name").result_rows
table(disks, ["disk", "type", "cache_path"])
if not str(ver).startswith("26.8") or len(policies) < 3:
    print("ожидалась версия 26.8 и политики hot_cold (2 тома) и s3_only")
    sys.exit(1)
