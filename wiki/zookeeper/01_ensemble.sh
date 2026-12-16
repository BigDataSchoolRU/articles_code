# Демо 1: роли узлов и четырёхбуквенные команды. ZooKeeper 3.9.3 (образ zookeeper:3.9.3). Происхождение: скрипт автора; команды описаны в zookeeperAdmin, вывод даёт прогон.
set -u
cd "$(dirname "$0")" || exit 1

dc() { docker compose -p wiki-zookeeper exec -T "$@"; }

# Четырёхбуквенная команда уходит по TCP на клиентский порт узла
fourlw() {
  dc "$1" bash -c 'exec 3<>/dev/tcp/127.0.0.1/2181; printf "%s" "$0" >&3; timeout 3 cat <&3' "$2"
}

echo "== Роли узлов (zkServer.sh status) =="
for n in zoo1 zoo2 zoo3; do
  echo -n "$n: "
  dc "$n" zkServer.sh status 2>&1 | grep Mode
done

echo
echo "== ruok: жив ли сервер (ожидаем imok) =="
for n in zoo1 zoo2 zoo3; do
  echo -n "$n: "; fourlw "$n" ruok; echo
done

echo
echo "== srvr на zoo1 =="
fourlw zoo1 srvr

echo
echo "== mntr на zoo1 (выбранные метрики) =="
fourlw zoo1 mntr | awk -F'\t' '
  $1=="zk_version" || $1=="zk_server_state" || $1=="zk_znode_count" || $1=="zk_num_alive_connections" || $1=="zk_synced_followers" {print $1": "$2}
  # Размер данных печатаем в читаемых единицах
  $1=="zk_approximate_data_size" {printf "zk_approximate_data_size: %.2f КБ\n", $2/1024}
'
