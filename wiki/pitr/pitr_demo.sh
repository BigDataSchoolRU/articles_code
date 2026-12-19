# PostgreSQL 17.6 (образ postgres:17.6), Docker Compose v2. Происхождение: проверено прогоном на стенде 2026-12-19.
# Запуск: bash pitr_demo.sh (сервис из compose.yaml уже поднят и чист: том создан заново).
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
P=/var/lib/postgresql/pitr   # общий каталог в томе: data, archive, base

dc() { docker compose -p wiki-pitr -f "$DIR/compose.yaml" "$@"; }
q()  { dc exec -T postgres psql -U postgres -d postgres -v ON_ERROR_STOP=1 -AtX -c "$1"; }

# Байты в читаемые единицы с шагом 1024.
hr() {
  awk -v b="$1" 'BEGIN {
    if (b < 1024) printf "%d Б", b;
    else if (b < 1048576) printf "%.1f КБ", b / 1024;
    else if (b < 1073741824) printf "%.1f МБ", b / 1048576;
    else printf "%.2f ГБ", b / 1073741824;
  }'
}
dir_size() { hr "$(dc exec -T postgres du -sb "$1" | cut -f1)"; }

echo "== Шаг 1. Архивирование журнала"
# Каталоги архива и базовой копии создаём от root и отдаём пользователю postgres:
# родительский каталог в томе принадлежит root, сервер сам туда писать не может.
dc exec -T -u root postgres install -d -o postgres -g postgres "$P/archive" "$P/base"
q "select version()"
q "select name, setting from pg_settings where name in ('wal_level','archive_mode','archive_command') order by name"

echo "== Шаг 2. Данные до копии и базовая копия"
q "create table orders (
     id bigint generated always as identity primary key,
     batch text not null,
     payload text not null,
     created_at timestamptz not null default clock_timestamp())"
q "insert into orders (batch, payload)
   select 'before_backup', md5(g::text) from generate_series(1, 1000) g"
# -X none: журнал в копию не кладём, при восстановлении он придёт только из архива.
# -c fast: не ждём планового checkpoint.
dc exec -T -u postgres postgres pg_basebackup -U postgres -D "$P/base" -Fp -X none -c fast
echo "базовая копия: $(dir_size "$P/base")"

echo "== Шаг 3. Данные после копии, метка времени, ошибочный DELETE"
q "insert into orders (batch, payload)
   select 'after_backup', md5(g::text) from generate_series(1, 1000) g"
sleep 2
# Метка берётся по часам сервера: с ней сравниваются времена COMMIT в журнале.
TARGET_TS="$(q "select clock_timestamp()")"
echo "метка восстановления: $TARGET_TS"
sleep 2
q "delete from orders"
echo "строк после DELETE: $(q "select count(*) from orders")"

# Закрываем текущий сегмент и ждём его в архиве: каталог pg_wal ниже будет стёрт,
# и всё, что не попало в архив, пропадёт вместе с ним.
SEG="$(q "select pg_walfile_name(pg_switch_wal())")"
for _ in $(seq 1 60); do
  if dc exec -T postgres test -f "$P/archive/$SEG"; then break; fi
  sleep 1
done
dc exec -T postgres test -f "$P/archive/$SEG"
echo "последний сегмент в архиве: $SEG"
echo "архив журнала: $(dir_size "$P/archive")"
q "select 'archived_count=' || archived_count || ' failed_count=' || failed_count from pg_stat_archiver"

echo "== Шаг 4. Остановка, развёртывание копии, цель восстановления"
dc stop postgres
# Разовый контейнер с тем же томом: сервер остановлен, каталог данных можно заменить.
dc run --rm --no-deps -T -u postgres \
  -e TARGET_TS="$TARGET_TS" -e PITR_DIR="$P" \
  --entrypoint bash postgres -s <<'EOS'
set -euo pipefail
# Текущий каталог данных убираем целиком, вместе с pg_wal.
find "$PGDATA" -mindepth 1 -delete
cp -a "$PITR_DIR/base/." "$PGDATA/"
# Откуда брать сегменты журнала и где остановить проигрывание.
cat >> "$PGDATA/postgresql.auto.conf" <<CONF
restore_command = 'cp $PITR_DIR/archive/%f %p'
recovery_target_time = '$TARGET_TS'
recovery_target_action = 'promote'
CONF
# Файл-сигнал: сервер стартует в режиме восстановления из архива.
touch "$PGDATA/recovery.signal"
echo "параметры восстановления:"
grep -E '^(restore_command|recovery_target)' "$PGDATA/postgresql.auto.conf"
EOS
dc up -d --wait

echo "== Шаг 5. Проверка"
# Сервер принимает чтение ещё во время проигрывания журнала, ждём выхода из восстановления.
IN_RECOVERY=t
for _ in $(seq 1 120); do
  IN_RECOVERY="$(q "select pg_is_in_recovery()" 2>/dev/null || true)"
  if [ "$IN_RECOVERY" = "f" ]; then break; fi
  sleep 1
done
echo "pg_is_in_recovery: $IN_RECOVERY"
# Строки журнала сервера про восстановление; формулировки зависят от версии, поэтому отсутствие совпадений не ошибка.
dc logs --no-log-prefix postgres 2>&1 \
  | grep -E 'point-in-time recovery|recovery stopping|archive recovery complete|selected new timeline' || true

q "select batch, count(*) from orders group by batch order by batch"
TOTAL="$(q "select count(*) from orders")"
echo "строк после восстановления: $TOTAL"
echo "линия времени: $(q "select timeline_id from pg_control_checkpoint()")"
echo "размер базы: $(q "select pg_size_pretty(pg_database_size('postgres'))")"

if [ "$IN_RECOVERY" != "f" ] || [ "$TOTAL" != "2000" ]; then
  echo "ПРОВЕРКА НЕ ПРОШЛА: ожидалось 2000 строк и завершённое восстановление"
  exit 1
fi
echo "OK: обе партии на месте, DELETE не применён"
