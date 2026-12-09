from dataclasses import dataclass
from datetime import date
from math import isfinite

import numpy as np

from .spec import FEATURE_RANGES


@dataclass(frozen=True)
class StopVisit:
    key: str
    service_day: date
    route_code: str
    stop_code: str
    features: tuple[float, ...]
    planned_seconds: int
    actual_seconds: float | None


def number(values, field, bounds, *, whole=False):
    value = values.get(field)
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise ValueError(f"{field} 必须为数值")
    low, high = bounds
    if not low <= value <= high or not isfinite(value):
        raise ValueError(f"{field} 取值必须在 {low} 和 {high} 之间")
    if whole and int(value) != value:
        raise ValueError(f"{field} 必须为整数")
    return int(value) if whole else float(value)


def parse_visit(row):
    values = row["values"]
    try:
        day = date.fromisoformat(values.get("service_day", ""))
    except (TypeError, ValueError) as exc:
        raise ValueError("service_day 必须符合 YYYY-MM-DD") from exc
    if day.isoformat() != values["service_day"]:
        raise ValueError("service_day 必须符合 YYYY-MM-DD")
    route = values.get("route_code")
    stop = values.get("stop_code")
    if not isinstance(route, str) or not route.strip() or not isinstance(stop, str) or not stop.strip():
        raise ValueError("线路和站点代码均为必填")
    features = tuple(
        number(values, field, bounds, whole=field.endswith("_count"))
        for field, bounds in FEATURE_RANGES.items()
    )
    if features[0] + features[1] > 140:
        raise ValueError("上下车合计超过该项目支持的大巴双向流量 140 人次")
    actual = None
    if row["group"] == "reference":
        actual = number(values, "actual_seconds", (1, 1800))
    elif values.get("actual_seconds") is not None:
        raise ValueError("待排班记录不得携带实际停留秒数")
    return StopVisit(
        row["key"], day, route, stop, features,
        number(values, "planned_seconds", (1, 1800), whole=True), actual,
    )


def partition(rows):
    if len(rows) > 5000:
        raise ValueError("单次模型任务最多处理 5000 条观测")
    references, candidates = [], []
    seen = set()
    for row in rows:
        key = row["key"]
        if key in seen:
            raise ValueError(f"记录编号重复：{key}")
        seen.add(key)
        visit = parse_visit(row)
        if row["group"] == "reference":
            references.append(visit)
        elif row["group"] == "candidate":
            candidates.append(visit)
        else:
            raise ValueError("观测分组必须为 reference 或 candidate")
    if not references or not candidates:
        raise ValueError("必须同时提供历史观测和待排班记录")
    if len({visit.service_day for visit in candidates}) != 1:
        raise ValueError("每次缓冲分配仅支持一个服务日")
    if max(visit.service_day for visit in references) >= candidates[0].service_day:
        raise ValueError("全部历史日期必须早于待排班服务日")
    return sorted(references, key=lambda visit: (visit.service_day, visit.key)), candidates


def matrix(visits):
    return np.asarray([visit.features for visit in visits], dtype=float)


def outcomes(visits):
    return np.asarray([visit.actual_seconds for visit in visits], dtype=float)
