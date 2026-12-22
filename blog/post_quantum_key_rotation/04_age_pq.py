# Пин: стенд alpine:3.25.1, версия age печатается ниже (age --version). Происхождение: авторский код статьи.
import sys

from lib.common import dc, fmt_size, wait_ready, die

wait_ready("client")

_, ver = dc("client", "age --version")
print("age:", ver.strip())

# Базовый путь: постквантовый ключ. Если -pq отвергнут, берём age-keygen без флага
mode = "age-keygen -pq"
rc, out = dc("client", "rm -f /tmp/age_key.txt; age-keygen -pq -o /tmp/age_key.txt")
if rc != 0:
    print("флаг -pq отвергнут:", out.strip()[:300])
    mode = "age-keygen без флага"
    rc, out = dc("client", "rm -f /tmp/age_key.txt; age-keygen -o /tmp/age_key.txt")
    if rc != 0:
        die(f"ошибка: age-keygen не создал ключ: {out[:1000]}")
print("режим:", mode)

_, rec = dc("client", "age-keygen -y /tmp/age_key.txt")
rec = rec.strip()
print("получатель начинается с:", rec[:12], "| длина:", len(rec), "символов")
_, n = dc("client", "grep -c '^AGE-SECRET-KEY-PQ-1' /tmp/age_key.txt")
print("секрет с префиксом AGE-SECRET-KEY-PQ-1 (строк):", n.strip(), "(сам ключ не печатаем)")

# Синтетический файл, шифрование, расшифровка, сверка sha256
rc, out = dc("client", (
    "seq 1 200000 > /tmp/plain.txt && "
    f"age -r {rec} -o /tmp/plain.age /tmp/plain.txt && "
    "age -d -i /tmp/age_key.txt -o /tmp/plain.out /tmp/plain.age && "
    "sha256sum /tmp/plain.txt /tmp/plain.out && "
    "stat -c %s /tmp/plain.txt /tmp/plain.age"))
if rc != 0:
    die(f"ошибка: цикл age не прошёл: {out[:1000]}")
lines = out.split()
h1, h2 = lines[0], lines[2]
sz_plain, sz_enc = int(lines[4]), int(lines[5])
print("sha256 исходник :", h1[:16] + "...")
print("sha256 после age:", h2[:16] + "...")
print("совпадают:", h1 == h2)
print("размер исходника:", fmt_size(sz_plain))
print("размер шифртекста:", fmt_size(sz_enc), "| накладные:", fmt_size(sz_enc - sz_plain))

# Граничный случай: чужой ключ не должен расшифровать
rc, out = dc("client", "age-keygen -o /tmp/other.txt 2>/dev/null; "
                       "age -d -i /tmp/other.txt -o /tmp/never.out /tmp/plain.age")
print("чужой ключ отвергнут:", rc != 0)
if h1 != h2 or rc == 0:
    sys.exit(1)
