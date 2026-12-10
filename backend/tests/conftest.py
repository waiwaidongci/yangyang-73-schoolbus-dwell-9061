import os
import sys
from datetime import date, timedelta
from pathlib import Path
from random import Random

# src.config.runtime 在导入时读取环境变量；测试不依赖真实数据库与 JWT。
os.environ.setdefault("JWT_SECRET", "test-secret")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

ROUTES = ("WB-01", "WB-02", "WB-03")
STOPS = (
    "南榆广场", "梧尾桥", "北桥巷",
    "港风路口", "禾风操场", "东篱弄",
    "纸鸢里", "临岑巷", "西埭圩",
)
STOPS_PER_ROUTE = 3
DEMO_DAY = date(2026, 11, 25)
ROUTE_EFFECT = {"WB-01": 0.0, "WB-02": 4.0, "WB-03": 20.0}


def _record(key, group, service_day, route, stop, features, planned, actual=None):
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


def synthetic_rows(*, history_days=12, c_extra=20.0, seed=7311, candidate_day=DEMO_DAY):
    """三条线、每线两站，合成数据带稳定的线路级系统偏差（C 线偏长）。"""
    random = Random(seed)
    rows = []
    for day_offset in range(history_days + 8, 8, -1):
        service_day = candidate_day - timedelta(days=day_offset)
        for route_index, route in enumerate(ROUTES):
            for stop_index in range(STOPS_PER_ROUTE):
                boarding = random.randrange(6, 30)
                alighting = random.randrange(2, 16)
                walk = random.choice([8, 16, 24, 32, 40]) + random.random()
                rain = random.uniform(0, 5)
                curb = random.uniform(1.4, 3.2)
                light = random.uniform(300, 1600)
                effect = c_extra if route == "WB-03" else ROUTE_EFFECT[route]
                actual = 22 + 2.0 * boarding + 1.6 * alighting + 0.25 * walk + effect
                actual += random.uniform(-3, 3)
                stop = STOPS[route_index * STOPS_PER_ROUTE + stop_index]
                rows.append(_record(
                    f"H-{service_day.isoformat()}-{route}-{stop_index}", "reference",
                    service_day, route, stop,
                    (boarding, alighting, round(walk, 2), round(rain, 2), round(curb, 2), round(light, 2)),
                    80, round(actual, 2),
                ))
    candidates = []
    for route_index, route in enumerate(ROUTES):
        for stop_index in range(STOPS_PER_ROUTE):
            candidates.append(_record(
                f"P-{route}-{stop_index}", "candidate", candidate_day, route,
                STOPS[route_index * STOPS_PER_ROUTE + stop_index],
                (14 + stop_index * 4, 6, 24.0, 2.0, 2.2, 1000), 70,
            ))
    return rows + candidates


def default_settings(**overrides):
    settings = {
        "selected_features": 3,
        "neighbors": 5,
        "holdout_days": 4,
        "buffer_budget_seconds": 200,
        "minimum_extra_seconds": 10,
        "ab_route_cap_seconds": 140,
        "route_coverage_target": 0.9,
    }
    settings.update(overrides)
    return settings
