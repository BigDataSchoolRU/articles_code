#!/bin/bash
# Пин: OpenSSL 3.5.4 в образе python:3.13.9-slim-trixie, Docker Compose v2. Происхождение: сценарий по брифу; ожидаемые размеры взяты из таблицы 3 FIPS 203, фактические печатает прогон.
# Запуск: из каталога с compose.yaml после `docker compose -p wiki-ml_kem up -d --wait`.
set -u
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR" || exit 1

# Весь сценарий выполняется внутри контейнера сервиса kem; heredoc в кавычках, хост ничего не подставляет
docker compose -p wiki-ml_kem exec -T kem sh -s <<'EOF'
set -eu
# Рабочий каталог внутри контейнера, удаляется вместе с ним при down -v
cd "$(mktemp -d)"

# Печатает размер файла в байтах рядом с ожидаемым значением
size() {
  label="$1"; file="$2"; expected="$3"
  n=$(wc -c < "$file")
  echo "$label: $n байт (ожидается по FIPS 203: $expected)"
}

echo "== 1. Версия OpenSSL"
openssl version

echo "== 2. Ключевая пара ML-KEM-768 (KeyGen)"
openssl genpkey -algorithm ML-KEM-768 -out priv.pem
openssl pkey -in priv.pem -pubout -out pub.pem

echo "== 3. Инкапсуляция по открытому ключу (Encaps)"
openssl pkeyutl -encap -pubin -inkey pub.pem -out ct.bin -secret ss_sender.bin

echo "== 4. Декапсуляция закрытым ключом (Decaps)"
openssl pkeyutl -decap -inkey priv.pem -in ct.bin -secret ss_receiver.bin

echo "== 5. Сравнение общих секретов"
if cmp ss_sender.bin ss_receiver.bin; then
  echo "секреты совпали"
else
  echo "секреты РАЗЛИЧАЮТСЯ"
  exit 1
fi

echo "== 6. Размеры ML-KEM-768 в байтах"
# Шифртекст и общий секрет лежат в файлах в сыром виде
size "шифртекст ct.bin" ct.bin 1088
size "общий секрет ss_sender.bin" ss_sender.bin 32
# Открытый ключ в DER: это SubjectPublicKeyInfo, т.е. сырой ключ плюс обёртка, поэтому файл больше 1184
openssl pkey -pubin -in pub.pem -outform DER -out pub.der
der=$(wc -c < pub.der)
echo "открытый ключ pub.der (DER, SubjectPublicKeyInfo): $der байт"
echo "сырой ключ инкапсуляции по FIPS 203: 1184 байт; обёртка добавляет $((der - 1184)) байт"

echo "== 7. Размер шифртекста для ML-KEM-512 и ML-KEM-1024"
for spec in 512:768 1024:1568; do
  lvl="${spec%%:*}"; exp="${spec##*:}"
  openssl genpkey -algorithm "ML-KEM-$lvl" -out "priv$lvl.pem"
  openssl pkey -in "priv$lvl.pem" -pubout -out "pub$lvl.pem"
  openssl pkeyutl -encap -pubin -inkey "pub$lvl.pem" -out "ct$lvl.bin" -secret "ss$lvl.bin"
  size "ML-KEM-$lvl шифртекст" "ct$lvl.bin" "$exp"
done
EOF
