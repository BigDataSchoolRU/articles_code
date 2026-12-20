# Python 3.13, только stdlib. Игрушечный LWE: малые параметры, стойкости нет, только для объяснения. Написан по брифу, не прогнан.
# Сценарий: шифрование бита на Learning With Errors, граница по шуму и взлом перебором при крошечной размерности.
import itertools
import random

rng = random.Random(2026)  # фиксированное зерно: вывод воспроизводим


def keygen(n, m, q, noise):
    s = [rng.randrange(q) for _ in range(n)]
    A = [[rng.randrange(q) for _ in range(n)] for _ in range(m)]
    e = [rng.randint(-noise, noise) for _ in range(m)]
    b = [(sum(A[i][j] * s[j] for j in range(n)) + e[i]) % q for i in range(m)]
    return s, (A, b)


def encrypt(pub, bit, q):
    A, b = pub
    n = len(A[0])
    subset = [i for i in range(len(A)) if rng.random() < 0.5]  # случайное подмножество строк
    u = [sum(A[i][j] for i in subset) % q for j in range(n)]
    v = (sum(b[i] for i in subset) + bit * (q // 2)) % q
    return u, v


def decrypt(s, ct, q):
    u, v = ct
    d = (v - sum(u[j] * s[j] for j in range(len(s)))) % q
    # близко к 0 -> бит 0, близко к q/2 -> бит 1
    return 1 if q // 4 < d < 3 * q // 4 else 0


def error_rate(n, m, q, noise, trials=2000):
    s, pub = keygen(n, m, q, noise)
    bad = 0
    for t in range(trials):
        bit = t % 2
        if decrypt(s, encrypt(pub, bit, q), q) != bit:
            bad += 1
    return bad / trials


print("== Базовый путь: n=10, m=20, q=257, шум {-1,0,1} ==")
n, m, q = 10, 20, 257
r = error_rate(n, m, q, 1)
print(f"ошибок расшифровки на 2000 битах: {r * 100:.2f} %")
pub_bytes = (m * n + m) * 2
print(f"открытый ключ (A, b): {pub_bytes} Б при 2 Б на число; шифртекст бита: {(n + 1) * 2} Б")
if r != 0:
    raise SystemExit("при малом шуме ошибок быть не должно")

print("== Граница: шум растёт, суммарная ошибка выходит за q/4 ==")
for noise in (1, 4, 8, 16):
    r = error_rate(n, m, q, noise)
    print(f"шум до ±{noise}: ошибок {r * 100:.2f} %  (порог q/4 = {q // 4})")

print("== Взлом перебором при n=2, q=257 ==")
n2, m2 = 2, 12
s_true, (A, b) = keygen(n2, m2, q, 1)
found = []
for cand in itertools.product(range(q), repeat=n2):
    ok = True
    for i in range(m2):
        res = (b[i] - sum(A[i][j] * cand[j] for j in range(n2))) % q
        if res not in (0, 1, q - 1):  # остаток должен быть шумом из {-1,0,1}
            ok = False
            break
    if ok:
        found.append(list(cand))
print(f"перебрано {q ** n2} кандидатов, подходит: {found}, настоящий секрет: {s_true}")
if s_true not in found:
    raise SystemExit("секрет не найден")
print(f"при n=10 перебор потребовал бы порядка {q ** 10:.2e} кандидатов; реальные схемы берут размерность в сотни и структуру модулей")
print("учебный пример: параметры малы, стойкости нет")
