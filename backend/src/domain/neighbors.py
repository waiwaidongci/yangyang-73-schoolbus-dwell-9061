from dataclasses import dataclass

from sklearn.neighbors import KNeighborsRegressor
from sklearn.preprocessing import StandardScaler


@dataclass
class DwellModel:
    columns: tuple[int, ...]
    scaler: StandardScaler
    regressor: KNeighborsRegressor

    def predict(self, features):
        scaled = self.scaler.transform(features[:, self.columns])
        distances, _ = self.regressor.kneighbors(scaled)
        return self.regressor.predict(scaled), distances[:, -1]


def fit(features, outcomes, columns, neighbors):
    scaler = StandardScaler()
    scaled = scaler.fit_transform(features[:, columns])
    regressor = KNeighborsRegressor(
        n_neighbors=neighbors, weights="distance", algorithm="kd_tree", n_jobs=1,
    )
    regressor.fit(scaled, outcomes)
    return DwellModel(columns, scaler, regressor)
