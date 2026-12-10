from math import ceil

from .data import matrix
from .spec import AB_ROUTE_SUFFIXES, MANUAL_REVIEW_ROUTE


def is_ab_route(route_code):
    return route_code[-2:] in AB_ROUTE_SUFFIXES


def assign(candidates, prediction_model, quality, settings):
    predictions, distances = prediction_model.predict(matrix(candidates))
    budget = settings["buffer_budget_seconds"]
    ab_cap = settings["ab_route_cap_seconds"]
    route_margins = quality["route_margin_seconds"]
    items = []
    proposed = []
    for visit, prediction, distance in zip(candidates, predictions, distances):
        margin = route_margins.get(visit.route_code, quality["margin_seconds"])
        upper = ceil(prediction + margin)
        required = max(upper - visit.planned_seconds, 0)
        item = {
            "key": visit.key,
            "route_code": visit.route_code,
            "stop_code": visit.stop_code,
            "service_day": visit.service_day.isoformat(),
            "predicted_seconds": round(float(prediction), 2),
            "planning_upper_seconds": upper,
            "margin_seconds": round(float(margin), 2),
            "planned_seconds": visit.planned_seconds,
            "requested_extra_seconds": required,
            "allocated_extra_seconds": 0,
            "distance_to_last_neighbor": round(float(distance), 6),
            "passenger_movements": int(visit.features[0] + visit.features[1]),
            "action": None,
            "reason": None,
        }
        review_reason = ""
        if quality["selected_mae_seconds"] > quality["median_baseline_mae_seconds"]:
            review_reason = "holdout_below_median_baseline"
        elif distance > quality["distance_limit"] + 1e-9:
            review_reason = "outside_neighbor_support"
        if review_reason:
            item.update(action="manual_review", reason=review_reason)
        elif required < settings["minimum_extra_seconds"]:
            item.update(action="keep_schedule", reason="within_planning_tolerance")
        else:
            proposed.append(item)
        items.append(item)

    guarded = _protect_manual_route(items, candidates)

    # 兜底改回自动的站点原本不在队列里，这里从全量条目统一重建待排队列表。
    proposed = [item for item in items if item.get("action") is None]
    proposed.sort(key=lambda item: (-item["requested_extra_seconds"], -item["passenger_movements"], item["key"]))
    ab_used = 0
    for item in proposed:
        required = item["requested_extra_seconds"]
        if required < settings["minimum_extra_seconds"]:
            item.update(action="keep_schedule",
                        reason="manual_route_guard_kept_auto" if item["key"] in guarded else "within_planning_tolerance")
            continue
        if required > budget:
            item.update(action="defer_budget", reason="remaining_buffer_insufficient")
            continue
        if is_ab_route(item["route_code"]) and ab_used + required > ab_cap:
            item.update(action="defer_budget", reason="ab_route_cap_reached")
            continue
        item.update(
            action="extend_stop",
            reason="manual_route_guard_kept_auto" if item["key"] in guarded else "buffer_allocated",
            allocated_extra_seconds=required,
        )
        budget -= required
        if is_ab_route(item["route_code"]):
            ab_used += required

    ab_allocated = sum(
        item["allocated_extra_seconds"]
        for item in items
        if item["action"] == "extend_stop" and is_ab_route(item["route_code"])
    )
    return sorted(items, key=lambda item: item["key"]), budget, ab_allocated


def _protect_manual_route(items, candidates):
    """C 线不能整条转人工：保留该线近邻距离最小的站点走自动流程。"""
    route_codes = {visit.route_code for visit in candidates}
    c_routes = sorted(code for code in route_codes if code[-2:] == MANUAL_REVIEW_ROUTE)
    guarded = set()
    for route in c_routes:
        route_items = [item for item in items if item["route_code"] == route]
        if route_items and all(item["action"] == "manual_review" for item in route_items):
            fallback = min(route_items, key=lambda item: (item["distance_to_last_neighbor"], item["key"]))
            fallback["action"] = None
            guarded.add(fallback["key"])
    return guarded
