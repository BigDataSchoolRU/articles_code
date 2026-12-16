# Демо 2: znode, версии, watch, эфемерные узлы. ZooKeeper 3.9.3 (образ zookeeper:3.9.3). Происхождение: скрипт автора; семантика описана в zookeeperProgrammers/zookeeperOver, вывод даёт прогон.
set -u
cd "$(dirname "$0")" || exit 1

dc() { docker compose -p wiki-zookeeper exec -T "$@"; }
# Обёртка над zkCli: убираем строки лога, оставляем ответы команд
zk() {
  local node=$1; shift
  dc "$node" zkCli.sh -server localhost:2181 "$@" 2>&1 | grep -vE '^[0-9]{4}-[0-9]{2}-[0-9]{2} |^Connecting to|^$|^WATCHER::$|^JLine|^Welcome'
}
TMP=$(mktemp -d)

echo "== Постоянные znode и версия =="
zk zoo1 deleteall /demo >/dev/null
zk zoo1 create /demo root
zk zoo1 create /demo/cfg v1
zk zoo1 get -s /demo/cfg | grep -E '^v1|dataVersion|ephemeralOwner'

echo
echo "== Условная запись: set -v 0 проходит один раз =="
zk zoo1 set -v 0 /demo/cfg v2 | grep -E 'dataVersion'
echo "-- повтор с устаревшей версией 0 (ожидаем BadVersion):"
zk zoo1 set -v 0 /demo/cfg v-stale

echo
echo "== Чтение с другого узла (sync, затем get на zoo3) =="
printf 'sync /demo/cfg\nget /demo/cfg\nquit\n' | dc zoo3 zkCli.sh -server localhost:2181 2>&1 | grep -E '^v2|^v-stale|BadVersion'

echo
echo "== Watch: сессия на zoo2 ждёт изменения, set идёт через zoo1 =="
{ printf 'get -w /demo/cfg\n'; sleep 6; printf 'quit\n'; } | dc zoo2 zkCli.sh -server localhost:2181 >"$TMP/watch.txt" 2>&1 &
WPID=$!
sleep 3
zk zoo1 set /demo/cfg v3 >/dev/null
wait "$WPID"
grep -E 'WatchedEvent state:SyncConnected type:Node' "$TMP/watch.txt"

echo
echo "== Эфемерный узел живёт, пока жива сессия =="
{ printf 'create -e /demo/eph alive\n'; sleep 6; printf 'quit\n'; } | dc zoo1 zkCli.sh -server localhost:2181 >"$TMP/eph.txt" 2>&1 &
EPID=$!
sleep 3
echo "-- сессия открыта, ls /demo на zoo3:"
zk zoo3 ls /demo
echo "-- ephemeralOwner узла (не 0x0 = эфемерный):"
zk zoo3 stat /demo/eph | grep ephemeralOwner
wait "$EPID"
sleep 1
echo "-- сессия закрыта (quit), ls /demo на zoo3:"
zk zoo3 ls /demo

rm -rf "$TMP"
