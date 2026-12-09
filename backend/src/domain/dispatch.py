from math import ceil

from .data import matrix


def assign(candidates, prediction_model, quality, settings):
    predictions, distances = prediction_model.predict(matrix(candidates))
    budget = settings["buffer_budget_seconds"]
    items = []
    proposed = []
    for visit, prediction, distance in zip(candidates, predictions, distances):
        upper = ceil(prediction + quality["margin_seconds"])
        required = max(upper - visit.planned_seconds, 0)
        item = {
            "key": visit.key,
            "route_code": visit.route_code,
            "stop_code": visit.stop_code,
            "service_day": visit.service_day.isoformat(),
            "predicted_seconds": round(float(prediction), 2),
            "planning_upper_seconds": upper,
            "planned_seconds": visit.planned_seconds,
            "requested_extra_seconds": required,
            "allocated_extra_seconds": 0,
            "distance_to_last_neighbor": round(float(distance), 6),
            "passenger_movements": int(visit.features[0] + visit.features[1]),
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

    proposed.sort(key=lambda item: (-item["requested_extra_seconds"], -item["passenger_movements"], item["key"]))
    for item in proposed:
        required = item["requested_extra_seconds"]
        if required <= budget:
            item.update(action="extend_stop", reason="buffer_allocated", allocated_extra_seconds=required)
            budget -= required
        else:
            item.update(action="defer_budget", reason="remaining_buffer_insufficient")
    return sorted(items, key=lambda item: item["key"]), budget
