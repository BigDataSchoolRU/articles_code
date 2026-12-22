# Python 3.12, только stdlib; синтетическая геометрия двух маршрутов (не данные портала СПб), общая для генератора и Spark-задания
import math

# Начало локальной плоской системы координат (метры), равнопромежуточная проекция
LAT0, LON0 = 59.93, 30.32
M_PER_DEG = 111320.0
COS0 = math.cos(math.radians(LAT0))

# Параметры сопоставления из статьи-повода: радиус кандидатов 75 м, sigma GPS 15 м, порог уверенности 0.8
SIGMA = 15.0
RADIUS = 75.0
CONF_MIN = 0.8
# Вес состояния «вне маршрута»: эквивалент бокового отклонения 2.5 sigma (выбор автора демо, не из статьи)
W_OFF = math.exp(-0.5 * 2.5 ** 2)

ROUTES = {
    'R1': [(0, 0), (1000, 0), (2000, 0), (3000, 0), (4000, 0)],
    'R2': [(0, 500), (1500, 500), (1500, 2000), (3000, 2000)],
}


def to_latlon(x, y):
    return LAT0 + y / M_PER_DEG, LON0 + x / (M_PER_DEG * COS0)


def segments(route):
    # Участок = отрезок ломаной: (id, ax, ay, qx, qy)
    pts = ROUTES[route]
    return [(f'{route}-S{i + 1}', float(a[0]), float(a[1]), float(b[0]), float(b[1]))
            for i, (a, b) in enumerate(zip(pts, pts[1:]))]


def route_length(route):
    return sum(math.hypot(q - a, r - b) for _, a, b, q, r in segments(route))


def point_at(route, s):
    # Точка на ломаной на расстоянии s метров от начала
    for _, ax, ay, qx, qy in segments(route):
        ln = math.hypot(qx - ax, qy - ay)
        if s <= ln:
            k = s / ln
            return ax + k * (qx - ax), ay + k * (qy - ay)
        s -= ln
    _, _, _, qx, qy = segments(route)[-1]
    return qx, qy
