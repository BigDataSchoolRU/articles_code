# Python 3.13, только stdlib (hashlib, secrets). Подпись Лэмпорта на SHA-256: учебная, одноразовая. Написан по брифу, не прогнан.
# Сценарий: подпись и проверка, подделка под другое сообщение, утечка секрета при повторном использовании ключа.
import hashlib
import secrets


def H(b: bytes) -> bytes:
    return hashlib.sha256(b).digest()


def fmt(n: int) -> str:
    return f"{n} Б ({n / 1024:.2f} КБ)" if n >= 1024 else f"{n} Б"


def msg_bytes(amount) -> bytes:
    # Байтовые литералы не допускают кириллицу, поэтому кодируем строку в UTF-8
    return f"перевод {amount} условных единиц".encode("utf-8")


def bits(msg: bytes):
    d = int.from_bytes(H(msg), "big")
    return [(d >> (255 - i)) & 1 for i in range(256)]


def keygen():
    sk = [[secrets.token_bytes(32) for _ in range(2)] for _ in range(256)]
    pk = [[H(x) for x in pair] for pair in sk]
    return sk, pk


def sign(sk, msg):
    return [sk[i][b] for i, b in enumerate(bits(msg))]  # раскрываем по одному секрету на бит дайджеста


def verify(pk, msg, sig):
    return all(H(sig[i]) == pk[i][b] for i, b in enumerate(bits(msg)))


sk, pk = keygen()
print(f"открытый ключ: {fmt(256 * 2 * 32)}; закрытый: {fmt(256 * 2 * 32)}; подпись: {fmt(256 * 32)}")

msg1 = msg_bytes(100)
other = msg_bytes(900)
sig1 = sign(sk, msg1)
print("проверка верной подписи:", verify(pk, msg1, sig1))
print("проверка под другим сообщением:", verify(pk, other, sig1))
assert verify(pk, msg1, sig1) and not verify(pk, other, sig1)

# Граничный случай: ключ одноразовый. Вторая подпись раскрывает ещё секреты.
msg2 = msg_bytes(200)
sig2 = sign(sk, msg2)
b1, b2 = bits(msg1), bits(msg2)
both = sum(1 for i in range(256) if b1[i] != b2[i])  # позиции, где известны оба секрета пары
print(f"после второй подписи обе половины пары раскрыты в {both} из 256 позиций")

# Атакующий собирает известные секреты и подделывает подпись под третье сообщение, если повезёт с битами
known = {}
for i in range(256):
    known[(i, b1[i])] = sig1[i]
    known[(i, b2[i])] = sig2[i]
tries = 0
forged = None
while tries < 200000 and forged is None:
    cand = msg_bytes(f"x{tries}")
    cb = bits(cand)
    if all((i, cb[i]) in known for i in range(256)):
        forged = cand
    tries += 1
print(f"полная подделка по двум подписям: {'найдена ' + forged.decode() if forged else 'не найдена за 200000 попыток'}")
print("вывод: ключ Лэмпорта одноразовый; частичная утечка растёт с каждой подписью, стойкости к повторному использованию нет")
print("учебный пример: хеш-подписи вроде SLH-DSA строят из этой идеи, но с деревьями и состоянием не на пользователе")
