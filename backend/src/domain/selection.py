import numpy as np
from sklearn.feature_selection import mutual_info_regression

from .spec import FEATURE_RANGES


def rank_features(features, targets):
    varying = np.flatnonzero(np.ptp(features, axis=0) > 0)
    if not varying.size or not np.ptp(targets):
        raise ValueError("训练集需要有变化的候选特征和停留秒数")
    names = tuple(FEATURE_RANGES)
    discrete = [names[column].endswith("_count") for column in varying]
    for offset, column in enumerate(varying):
        if discrete[offset]:
            _, counts = np.unique(features[:, column], return_counts=True)
            discrete[offset] = sum(counts[counts > 1]) >= 8
    scores = mutual_info_regression(
        features[:, varying], targets, discrete_features=discrete, random_state=73,
    )
    ranking = sorted(zip(varying, scores), key=lambda item: (-item[1], names[item[0]]))
    return tuple((int(column), float(score)) for column, score in ranking)


def explain_ranking(ranking, selected):
    names = tuple(FEATURE_RANGES)
    return [
        {"feature": names[column], "mutual_information_nats": round(score, 6), "selected": column in selected}
        for column, score in ranking
    ]
