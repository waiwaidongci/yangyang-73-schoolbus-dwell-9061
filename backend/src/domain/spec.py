TITLE = "梧湾校车·站点停留时长排班"
SUMMARY = "用过往停靠汇总筛选有用字段并预估停留时长，给下一班站点分配可用缓冲秒数。"
ALG = "互信息特征筛选与距离加权 kNN 回归"
FIELDS = {
    "service_day": "text",
    "route_code": "text",
    "stop_code": "text",
    "boarding_count": "count",
    "alighting_count": "count",
    "crossing_walk_m": "nonnegative",
    "rain_mm_h": "nonnegative",
    "curb_width_m": "nonnegative",
    "ambient_lux": "nonnegative",
    "planned_seconds": "count",
    "actual_seconds": "?number",
}
SETTINGS = {
    "selected_features": (3, 1, 6),
    "neighbors": (5, 2, 15),
    "holdout_days": (4, 2, 8),
    "buffer_budget_seconds": (100, 0, 3600),
    "minimum_extra_seconds": (10, 1, 60),
}
REQUIRED_GROUPS = ("reference", "candidate")
ACTIONS = ("extend_stop", "keep_schedule", "manual_review", "defer_budget")

FEATURE_RANGES = {
    "boarding_count": (0, 100),
    "alighting_count": (0, 100),
    "crossing_walk_m": (0, 300),
    "rain_mm_h": (0, 100),
    "curb_width_m": (0.5, 8),
    "ambient_lux": (0, 150_000),
}
