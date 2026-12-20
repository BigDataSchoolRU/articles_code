# Python 3.13, только stdlib. Что ломает квантовый компьютер, а что нет: игрушечный RSA и арифметика Гровера. Написан по брифу, не прогнан.
# Сценарий: классический взлом малого RSA перебором и оценка запаса симметрии и хешей. Алгоритм Шора здесь не запускается.
import hashlib
import math
import random
import time

rng = random.Random(7)


def is_prime(n):
    if n < 2:
        return False
    i = 2
    while i * i <= n:
        if n % i == 0:
            return False
        i += 1
    return True


def rand_prime(bits):
    while True:
        c = rng.getrandbits(bits) | (1 << (bits - 1)) | 1
        if is_prime(c):
            return c


def factor(n):
    i = 3
    while i * i <= n:
        if n % i == 0:
            return i, n // i
        i += 2
    return None


print("== Ломается: RSA, секрет прячется в разложении числа на множители ==")
print("классический перебор, время растёт экспоненциально по длине числа:")
last = None
for bits in (12, 16, 20, 22):
    p, q = rand_prime(bits), rand_prime(bits)
    while q == p:
        q = rand_prime(bits)
    n = p * q
    t = time.perf_counter()
    pq = factor(n)
    dt = (time.perf_counter() - t) * 1000
    print(f"  модуль {n.bit_length()} бит: разложен за {dt:.1f} мс")
    last = (p, q, n)
    assert pq and set(pq) == {p, q}

p, q, n = last
phi = (p - 1) * (q - 1)
# Экспонента должна быть взаимно проста с phi
e = 65537
while math.gcd(e, phi) != 1:
    e += 2
m = 123456 % n
c = pow(m, e, n)
# Атакующий знает только (n, e), факторизует n и получает d сам
f1, f2 = factor(n)
d_attack = pow(e, -1, (f1 - 1) * (f2 - 1))
print(f"игрушечный RSA: открытый текст {m}, расшифровка атакующим {pow(c, d_attack, n)}")
assert pow(c, d_attack, n) == m
print("для 2048 бит этот перебор невозможен, но алгоритм Шора на большом квантовом компьютере разлагает за полиномиальное время;")
print("то же относится к дискретному логарифму на эллиптических кривых (X25519, Ed25519). Оценки ресурсов - теоретические препринты, дат взлома нет.")

print("== Не ломается: симметричное шифрование и хеши (запас по Гроверу) ==")
print("Гровер даёт квадратичное ускорение перебора: поиск ключа из 2^k вариантов ~ 2^(k/2) шагов (порядок величины, без стоимости схемы)")
for name, k in [("AES-128", 128), ("AES-256", 256)]:
    print(f"  {name}: классически 2^{k}, с Гровером порядка 2^{k // 2}")
print("  вывод: AES-256 остаётся с запасом 2^128; AES-128 запас меньше, поэтому для долгих секретов берут 256")
d = hashlib.sha256(b"pq").digest()
print(f"  SHA-256: дайджест {len(d)} Б, поиск прообраза классически 2^256, с Гровером порядка 2^128")
print(f"  пример SHA3-256: {hashlib.sha3_256(b'pq').hexdigest()[:16]}...")
