# Python из образа python:3.13.9-slim-trixie в контейнере, stdlib + openssl 3.5 CLI. Размеры ключей, шифртекстов, подписей и время операций.
d = tempfile.mkdtemp()


def P(name):
    return os.path.join(d, name)


N = 9
msg = P("msg.bin")
with open(msg, "wb") as f:
    f.write(os.urandom(1024))


def _tlv(b, p):
    l = b[p + 1]
    p += 2
    if l & 0x80:
        k = l & 0x7F
        l = int.from_bytes(b[p:p + k], "big")
        p += k
    return p, l


def pub_raw_len(pub_pem):
    """Длина сырого открытого ключа: BIT STRING из SubjectPublicKeyInfo минус байт неиспользуемых бит."""
    der = run(["openssl", "pkey", "-pubin", "-in", pub_pem, "-outform", "DER"])
    p, l = _tlv(der, 0)
    p2, l2 = _tlv(der, p)
    p3, l3 = _tlv(der, p2 + l2)
    return l3 - 1


def priv_len(priv_pem):
    return len(run(["openssl", "pkey", "-in", priv_pem, "-outform", "DER"]))


def make_key(alg, tag):
    priv, pub = P(tag + ".pem"), P(tag + ".pub")
    run(["openssl", "genpkey", "-algorithm", alg, "-out", priv])
    run(["openssl", "pkey", "-in", priv, "-pubout", "-out", pub])
    return priv, pub


kem_rows, sig_rows = [], []

# --- X25519: обмен ключами Диффи-Хеллмана ---
a, apub = make_key("X25519", "xa")
b, bpub = make_key("X25519", "xb")
s1, s2 = P("s1"), P("s2")
run(["openssl", "pkeyutl", "-derive", "-inkey", a, "-peerkey", bpub, "-out", s1])
run(["openssl", "pkeyutl", "-derive", "-inkey", b, "-peerkey", apub, "-out", s2])
assert open(s1, "rb").read() == open(s2, "rb").read(), "секреты X25519 не совпали"
kem_rows.append({
    "alg": "X25519",
    "pub": pub_raw_len(apub), "priv": priv_len(a),
    "ct": pub_raw_len(bpub),  # у DH вместо шифртекста уходит открытый ключ второй стороны
    "secret": os.path.getsize(s1),
    "t_gen": med_ms(["openssl", "genpkey", "-algorithm", "X25519", "-out", P("t.pem")], N),
    "t_enc": med_ms(["openssl", "pkeyutl", "-derive", "-inkey", a, "-peerkey", bpub, "-out", s1], N),
    "t_dec": med_ms(["openssl", "pkeyutl", "-derive", "-inkey", b, "-peerkey", apub, "-out", s2], N),
})

# --- ML-KEM-768: инкапсуляция ключа ---
priv, pub = make_key("ML-KEM-768", "mlkem")
ct, k1, k2 = P("ct.bin"), P("k1"), P("k2")
enc = ["openssl", "pkeyutl", "-encap", "-pubin", "-inkey", pub, "-out", ct, "-secret", k1]
dec = ["openssl", "pkeyutl", "-decap", "-inkey", priv, "-in", ct, "-secret", k2]
run(enc)
run(dec)
assert open(k1, "rb").read() == open(k2, "rb").read(), "секреты ML-KEM не совпали"
kem_rows.append({
    "alg": "ML-KEM-768",
    "pub": pub_raw_len(pub), "priv": priv_len(priv),
    "ct": os.path.getsize(ct), "secret": os.path.getsize(k1),
    "t_gen": med_ms(["openssl", "genpkey", "-algorithm", "ML-KEM-768", "-out", P("t.pem")], N),
    "t_enc": med_ms(enc, N), "t_dec": med_ms(dec, N),
})

# --- подписи ---
for alg, n_sign in [("ED25519", N), ("ML-DSA-65", N), ("SLH-DSA-SHA2-128s", 3), ("SLH-DSA-SHA2-128f", 5)]:
    priv, pub = make_key(alg, alg)
    sig = P(alg + ".sig")
    sign = ["openssl", "pkeyutl", "-sign", "-inkey", priv, "-rawin", "-in", msg, "-out", sig]
    verify = ["openssl", "pkeyutl", "-verify", "-pubin", "-inkey", pub, "-rawin", "-in", msg, "-sigfile", sig]
    run(sign)
    run(verify)
    # Граничный случай: подпись под изменённым сообщением не проходит
    bad = P("bad.bin")
    data = bytearray(open(msg, "rb").read())
    data[0] ^= 1
    open(bad, "wb").write(data)
    r = subprocess.run(["openssl", "pkeyutl", "-verify", "-pubin", "-inkey", pub, "-rawin", "-in", bad, "-sigfile", sig], capture_output=True)
    assert r.returncode != 0, f"{alg}: подпись прошла под изменённым сообщением"
    sig_rows.append({
        "alg": alg,
        "pub": pub_raw_len(pub), "priv": priv_len(priv), "sig": os.path.getsize(sig),
        "t_gen": med_ms(["openssl", "genpkey", "-algorithm", alg, "-out", P("t.pem")], n_sign),
        "t_sign": med_ms(sign, n_sign), "t_verify": med_ms(verify, n_sign),
    })

print("Время: медиана запусков процесса openssl (включая старт процесса), не чистая криптография.")
print("Закрытый ключ: размер PKCS#8 DER-файла OpenSSL, не размер из стандарта.")
print()
print("== Обмен ключами ==")
for r in kem_rows:
    print(f"{r['alg']}: открытый ключ {fmt(r['pub'])}; закрытый {fmt(r['priv'])}; "
          f"шифртекст/ключ второй стороны {fmt(r['ct'])}; общий секрет {fmt(r['secret'])}")
    print(f"    keygen {r['t_gen']:.1f} мс; encap/derive {r['t_enc']:.1f} мс; decap/derive {r['t_dec']:.1f} мс")
print("== Подписи (сообщение 1024 Б) ==")
for r in sig_rows:
    print(f"{r['alg']}: открытый ключ {fmt(r['pub'])}; закрытый {fmt(r['priv'])}; подпись {fmt(r['sig'])}")
    print(f"    keygen {r['t_gen']:.1f} мс; sign {r['t_sign']:.1f} мс; verify {r['t_verify']:.1f} мс")
print("подпись под изменённым сообщением отклонена для всех алгоритмов")

# Сверка с размерами из FIPS 203/204/205
expected = [
    ("ML-KEM-768 открытый ключ", kem_rows[1]["pub"], 1184),
    ("ML-KEM-768 шифртекст", kem_rows[1]["ct"], 1088),
    ("ML-KEM-768 общий секрет", kem_rows[1]["secret"], 32),
    ("ML-DSA-65 открытый ключ", sig_rows[1]["pub"], 1952),
    ("ML-DSA-65 подпись", sig_rows[1]["sig"], 3309),
    ("SLH-DSA-SHA2-128s подпись", sig_rows[2]["sig"], 7856),
    ("SLH-DSA-SHA2-128f подпись", sig_rows[3]["sig"], 17088),
    ("SLH-DSA-SHA2-128s открытый ключ", sig_rows[2]["pub"], 32),
]
bad_rows = 0
print("== Сверка со стандартами (FIPS 203, 204, 205) ==")
for name, got, want in expected:
    ok = got == want
    bad_rows += (not ok)
    print(f"{name}: стенд {got} Б, стандарт {want} Б -> {'совпало' if ok else 'РАСХОЖДЕНИЕ'}")
print("JSON:" + json.dumps({"kem": kem_rows, "sig": sig_rows}))
if bad_rows:
    raise SystemExit(f"расхождений со стандартом: {bad_rows}")
