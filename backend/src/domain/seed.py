from datetime import date, timedelta
from random import Random

DEMO_DAY = date(2026, 11, 25)
STOPS = (
    ("WB-01", "南榆广场"),
    ("WB-01", "梧尾桥"),
    ("WB-02", "港风路口"),
    ("WB-02", "禾风操场"),
    ("WB-03", "纸鸢里"),
    ("WB-03", "临岑巷"),
)


def record(key, group, service_day, stop_index, features, planned, actual=None):
    route, stop = STOPS[stop_index]
    boarding, alighting, walk, rain, curb, light = features
    values = {
        "service_day": service_day.isoformat(),
        "route_code": route,
        "stop_code": stop,
        "boarding_count": boarding,
        "alighting_count": alighting,
        "crossing_walk_m": walk,
        "rain_mm_h": rain,
        "curb_width_m": curb,
        "ambient_lux": light,
        "planned_seconds": planned,
    }
    if actual is not None:
        values["actual_seconds"] = actual
    return {"key": key, "group": group, "values": values}


def demo():
    random = Random(7311)
    history = []
    for day_offset in range(18, 0, -1):
        service_day = DEMO_DAY - timedelta(days=day_offset)
        for sequence in range(18):
            boarding = random.randrange(4, 34)
            alighting = random.randrange(1, 19)
            walk = random.choice([8, 16, 24, 32, 40, 48, 56]) + random.random()
            rain = random.uniform(0, 6)
            curb = random.uniform(1.4, 3.4)
            light = random.uniform(200, 1800)
            actual = 22 + 2.1 * boarding + 1.8 * alighting + 0.29 * walk + 6 * (boarding >= 22)
            actual += random.uniform(-4, 4)
            if STOPS[sequence % len(STOPS)][0] == "WB-03":
                actual += 20.0
            history.append(record(
                f"WB-H-{service_day.day:02d}-{sequence:02d}", "reference", service_day, sequence % len(STOPS),
                (boarding, alighting, walk, rain, curb, light), 80, round(actual, 2),
            ))
    scenarios = (
        ("WB-P01", 0, (29, 12, 39, 3, 2.2, 1200), 63),
        ("WB-P02", 1, (12, 5, 20, 2, 2.2, 1000), 120),
        ("WB-P03", 2, (70, 55, 180, 22, 1.4, 300), 95),
        ("WB-P04", 3, (26, 12, 32, 3, 2.6, 1050), 54),
        ("WB-P05", 4, (17, 6, 25, 2, 2.8, 1150), 78),
        ("WB-P06", 5, (12, 5, 20, 2, 2.2, 1000), 45),
    )
    return history + [
        record(key, "candidate", DEMO_DAY, stop, features, planned)
        for key, stop, features, planned in scenarios
    ]
