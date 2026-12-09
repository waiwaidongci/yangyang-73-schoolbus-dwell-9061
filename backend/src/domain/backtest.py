import numpy as np

from .data import matrix, outcomes
from .neighbors import fit
from .selection import explain_ranking, rank_features


def evaluate(training, holdout, feature_count, neighbors):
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

    # 保守地估计上行误差和已见工况的参考距离。
    margin_seconds = max(0.0, float(np.quantile(signed_errors, 0.90, method="higher")))
    distance_limit = float(np.quantile(distances, 0.95, method="higher"))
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
        "margin_seconds": margin_seconds,
        "distance_limit": distance_limit,
    }
