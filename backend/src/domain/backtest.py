import numpy as np

from .data import matrix, outcomes
from .neighbors import fit
from .selection import explain_ranking, rank_features
from .spec import MIN_ROUTE_HOLDOUT


def evaluate(training, holdout, feature_count, neighbors, coverage_target):
    training_features, training_outcomes = matrix(training), outcomes(training)
    holdout_features, holdout_outcomes = matrix(holdout), outcomes(holdout)
    ranking = rank_features(training_features, training_outcomes)
    selected = tuple(column for column, score in ranking[:feature_count])
    all_columns = tuple(column for column, score in ranking)

    selected_model = fit(training_features, training_outcomes, selected, neighbors)
    full_model = fit(training_features, training_outcomes, all_columns, neighbors)
    predictions, distances = selected_model.predict(holdout_features)
    full_predictions, _ = full_model.predict(holdout_features)
    signed_errors = holdout_outcomes - predictions
    selected_mae = float(np.mean(np.abs(signed_errors)))
    baseline_mae = float(np.mean(np.abs(holdout_outcomes - np.median(training_outcomes))))

    # 全局余量保留为回退口径；分线路余量避免单条线路被整体口径掩盖。
    global_margin = max(0.0, float(np.quantile(signed_errors, 0.90, method="higher")))
    distance_limit = float(np.quantile(distances, 0.95, method="higher"))

    route_margins, route_coverage = {}, []
    for route in sorted({visit.route_code for visit in holdout}):
        indexes = [index for index, visit in enumerate(holdout) if visit.route_code == route]
        route_errors = signed_errors[indexes]
        # 建议上界为预测加余量后向上取整：余量取 90% 分位时，覆盖率严格高于九成。
        margin = max(0.0, float(np.quantile(route_errors, 0.90, method="higher")))
        upper_bounds = np.ceil(predictions[indexes] + margin)
        covered = int(np.count_nonzero(upper_bounds >= holdout_outcomes[indexes]))
        route_margins[route] = margin
        coverage = covered / len(indexes)
        route_coverage.append({
            "route_code": route,
            "holdout_records": len(indexes),
            "coverage": round(coverage, 4),
            "margin_seconds": margin,
        })
        if len(indexes) >= MIN_ROUTE_HOLDOUT and coverage < coverage_target:
            raise ValueError(
                f"线路 {route} 留出日覆盖率 {coverage:.0%} 低于要求 {coverage_target:.0%}，"
                "请补报该线路历史后再计算"
            )

    overall_upper = np.ceil(predictions + global_margin)
    overall_coverage = float(np.count_nonzero(overall_upper >= holdout_outcomes) / len(holdout))
    return selected_model, {
        "training_records": len(training),
        "holdout_records": len(holdout),
        "training_last_day": training[-1].service_day.isoformat(),
        "holdout_first_day": holdout[0].service_day.isoformat(),
        "holdout_last_day": holdout[-1].service_day.isoformat(),
        "feature_ranking": explain_ranking(ranking, selected),
        "selected_mae_seconds": selected_mae,
        "all_features_mae_seconds": float(np.mean(np.abs(holdout_outcomes - full_predictions))),
        "median_baseline_mae_seconds": baseline_mae,
        "margin_seconds": global_margin,
        "route_margin_seconds": route_margins,
        "route_coverage": route_coverage,
        "holdout_coverage": round(overall_coverage, 4),
        "coverage_target": coverage_target,
        "distance_limit": distance_limit,
    }
