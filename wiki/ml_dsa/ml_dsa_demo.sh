# ml_dsa_demo.sh: образ python:3.13.9-slim-trixie, OpenSSL 3.5.4. Ожидаемые размеры взяты из таблицы 2 FIPS 204 (документация); фактические значения печатает сам прогон.
# Сценарий не использует set -e: отклонённая подпись в шаге 5 ожидаема и не должна ронять скрипт.
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR" || exit 1

FAIL=0

# Выполнить команду внутри контейнера в рабочем каталоге /tmp/w
x() {
  docker compose -p wiki-ml_dsa exec -T openssl sh -c "cd /tmp/w && $1"
}

# Сравнить фактическое значение с ожидаемым из стандарта
check() {
  # $1 имя, $2 факт, $3 ожидание
  if [ "$2" = "$3" ]; then
    echo "OK: $1 = $2 байт (ожидалось $3)"
  else
    echo "РАСХОЖДЕНИЕ: $1 = $2 байт (ожидалось $3)"
    FAIL=1
  fi
}

docker compose -p wiki-ml_dsa exec -T openssl mkdir -p /tmp/w || exit 1

echo "== Шаг 1. Версия OpenSSL"
x 'openssl version' || FAIL=1

echo "== Шаг 2. Ключевая пара ML-DSA-65 (KeyGen)"
x 'openssl genpkey -algorithm ML-DSA-65 -out priv.pem' || FAIL=1
# Открытый ключ извлекается из закрытого
x 'openssl pkey -in priv.pem -pubout -out pub.pem' || FAIL=1
x 'head -n 1 pub.pem' || FAIL=1

echo "== Шаг 3. Подпись сообщения (Sign)"
x 'printf "hello ml-dsa\n" > msg.txt' || FAIL=1
# -rawin: подписываем сами байты файла, без предварительного хеширования на стороне утилиты
x 'openssl pkeyutl -sign -inkey priv.pem -rawin -in msg.txt -out sig.bin' || FAIL=1

echo "== Шаг 4. Проверка подписи (Verify), ожидается успех"
x 'openssl pkeyutl -verify -pubin -inkey pub.pem -rawin -in msg.txt -sigfile sig.bin'
rc=$?
echo "код проверки: $rc (ожидается 0)"
[ "$rc" -eq 0 ] || FAIL=1

echo "== Шаг 5. Изменённое сообщение, ожидается отказ"
# Копия сообщения с дописанным байтом, подпись остаётся прежней
x 'cp msg.txt msg_bad.txt && printf "!" >> msg_bad.txt' || FAIL=1
x 'openssl pkeyutl -verify -pubin -inkey pub.pem -rawin -in msg_bad.txt -sigfile sig.bin'
rc=$?
echo "код проверки: $rc (ожидается ненулевой)"
if [ "$rc" -eq 0 ]; then
  echo "ОШИБКА: подпись принята для изменённого сообщения"
  FAIL=1
fi

echo "== Шаг 6. Размеры ML-DSA-65 в байтах"
# Открытый ключ в DER: SubjectPublicKeyInfo, то есть сырой ключ плюс обёртка
x 'openssl pkey -pubin -in pub.pem -pubout -outform DER -out pub.der' || FAIL=1
sig=$(x 'wc -c < sig.bin' | tr -d ' \r\n')
pubder=$(x 'wc -c < pub.der' | tr -d ' \r\n')
check "подпись ML-DSA-65 (сырая, sig.bin)" "$sig" 3309
echo "открытый ключ в DER: $pubder байт; сырой ключ по FIPS 204 занимает 1952 байт, разница это обёртка SubjectPublicKeyInfo"
if [ -n "$pubder" ] && [ "$pubder" -gt 1952 ] 2>/dev/null; then
  echo "OK: DER больше сырых 1952 байт"
else
  echo "РАСХОЖДЕНИЕ: DER не больше 1952 байт"
  FAIL=1
fi

echo "== Шаг 7. Размер подписи ML-DSA-44 и ML-DSA-87"
for pair in "44 2420" "87 4627"; do
  set -- $pair
  x "openssl genpkey -algorithm ML-DSA-$1 -out priv$1.pem && openssl pkeyutl -sign -inkey priv$1.pem -rawin -in msg.txt -out sig$1.bin" || FAIL=1
  s=$(x "wc -c < sig$1.bin" | tr -d ' \r\n')
  check "подпись ML-DSA-$1" "$s" "$2"
done

if [ "$FAIL" -ne 0 ]; then
  echo "итог: есть расхождения"
  exit 1
fi
echo "итог: все проверки прошли"
exit 0
