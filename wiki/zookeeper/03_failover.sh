# Демо 3: перевыборы лидера и потеря кворума. ZooKeeper 3.9.3 (образ zookeeper:3.9.3). Происхождение: скрипт автора; поведение кворума описано в zookeeperOver, цифры времени даёт прогон.
set -u
cd "$(dirname "$0")" || exit 1

P="docker compose -p wiki-zookeeper"
dc() { $P exec -T "$@"; }
mode() { dc "$1" zkServer.sh status 2>&1 | grep -E 'Mode|Error' | head -n1; }

# Ждём, пока узел получит роль (до 40 с)
wait_mode() {
  for _ in $(seq 1 40); do
    if mode "$1" | grep -qE 'leader|follower'; then return 0; fi
    sleep 1
  done
  return 1
}

echo "== Исходные роли =="
LEADER=""
for n in zoo1 zoo2 zoo3; do
  m=$(mode "$n"); echo "$n: $m"
  echo "$m" | grep -q leader && LEADER=$n
done
if [ -z "$LEADER" ]; then echo "лидер не найден"; exit 1; fi

OTHERS=$(for n in zoo1 zoo2 zoo3; do [ "$n" != "$LEADER" ] && echo "$n"; done)
SURV1=$(echo "$OTHERS" | sed -n 1p)
SURV2=$(echo "$OTHERS" | sed -n 2p)

echo
echo "== Останавливаем лидера $LEADER =="
$P stop "$LEADER" >/dev/null 2>&1
T0=$(date +%s)
wait_mode "$SURV1"; wait_mode "$SURV2"
echo "перевыборы заняли около $(( $(date +%s) - T0 )) с"
for n in $OTHERS; do echo "$n: $(mode "$n")"; done

echo
echo "== Кворум 2 из 3: запись проходит =="
dc "$SURV1" zkCli.sh -server localhost:2181 create /after_failover ok 2>&1 | grep -E 'Created|Error|Exception'

echo
echo "== Останавливаем и второй узел $SURV2: остался 1 из 3, кворума нет =="
$P stop "$SURV2" >/dev/null 2>&1
sleep 5
echo "$SURV1: $(mode "$SURV1")"
echo "-- попытка записи без кворума (таймаут 20 с):"
timeout 20 $P exec -T "$SURV1" zkCli.sh -server localhost:2181 create /no_quorum x 2>&1 | grep -E 'Created|Exception|Connection|timed out|Unable' | head -n3
echo "rc записи: ${PIPESTATUS[0]} (124 = завис по таймауту, запись не прошла)"

echo
echo "== Возвращаем узлы, кворум восстанавливается =="
$P start "$LEADER" "$SURV2" >/dev/null 2>&1
for n in zoo1 zoo2 zoo3; do
  wait_mode "$n"
  echo "$n: $(mode "$n")"
done
