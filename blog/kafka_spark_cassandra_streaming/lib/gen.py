# kafka-python==2.2.15, Python 3.12; синтетика в формате, близком к GTFS Realtime vehicle; не данные портала СПб
import json
import math
import random
import time

from geometry import ROUTES, SIGMA, point_at, route_length, to_latlon

TOPIC = 'vehicle_positions'
VEH_PER_ROUTE = 6
TICK_S = 10          # интервал опроса позиций, как в статье-поводе
JUMP_P = 0.05        # доля грубых скачков GPS
DUP_P = 0.08         # немедленный повтор сообщения
LATE_P = 0.03        # повтор через два тика


def vehicles(seed):
    rng = random.Random(seed)
    out = []
    for r in ROUTES:
        for i in range(VEH_PER_ROUTE):
            out.append((f'{r}-V{i + 1:02d}', r, rng.uniform(6.0, 11.0), rng.uniform(0, route_length(r))))
    return out


def fresh(t, base_ts, seed):
    # Тик t детерминирован: свой генератор случайных чисел на тик
    rng = random.Random(seed * 100003 + t)
    res = []
    for vid, r, v, off in vehicles(seed):
        s = (off + v * TICK_S * t) % route_length(r)
        x, y = point_at(r, s)
        x += rng.gauss(0, SIGMA)
        y += rng.gauss(0, SIGMA)
        jump = rng.random() < JUMP_P
        if jump:
            a = rng.uniform(0, 2 * math.pi)
            d = rng.uniform(150, 300)
            x += d * math.cos(a)
            y += d * math.sin(a)
        lat, lon = to_latlon(x, y)
        msg = {'vehicle_id': vid, 'route_id': r, 'ts': base_ts + t * TICK_S,
               'lat': round(lat, 6), 'lon': round(lon, 6),
               'speed': round(max(0.0, v + rng.gauss(0, 1.0)), 2)}
        res.append({'msg': msg, 'dup': rng.random() < DUP_P,
                    'late': rng.random() < LATE_P, 'jump': jump})
    return res


def messages(first, last, base_ts, seed):
    out, jumps = [], 0
    for t in range(first, last):
        cur = fresh(t, base_ts, seed)
        jumps += sum(1 for c in cur if c['jump'])
        for c in cur:
            out.append(c['msg'])
            if c['dup']:
                out.append(c['msg'])
        if t >= 2:
            for c in fresh(t - 2, base_ts, seed):
                if c['late']:
                    out.append(c['msg'])
    return out, jumps


def keys(first, last, base_ts, seed):
    return {(m['vehicle_id'], m['ts']) for m in messages(first, last, base_ts, seed)[0]}


def produce(first, last, base_ts, seed, bootstrap='127.0.0.1:9092'):
    from kafka import KafkaProducer
    prod = None
    deadline = time.time() + 90
    while prod is None:
        try:
            prod = KafkaProducer(bootstrap_servers=bootstrap, acks='all', linger_ms=20,
                                 key_serializer=str.encode,
                                 value_serializer=lambda v: json.dumps(v, separators=(',', ':')).encode())
        except Exception as e:
            if time.time() > deadline:
                raise SystemExit(f'брокер Kafka недоступен на {bootstrap}: {e}')
            time.sleep(3)
    msgs, jumps = messages(first, last, base_ts, seed)
    futs = [prod.send(TOPIC, key=m['vehicle_id'], value=m) for m in msgs]
    prod.flush(60)
    nbytes = 0
    for f in futs:
        md = f.get(timeout=30)
        nbytes += md.serialized_value_size
    prod.close()
    uniq = {(m['vehicle_id'], m['ts']) for m in msgs}
    return {'sent': len(msgs), 'unique': len(uniq), 'duplicates': len(msgs) - len(uniq),
            'jumps': jumps, 'bytes': nbytes}
