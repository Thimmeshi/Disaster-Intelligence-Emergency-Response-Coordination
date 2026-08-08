import numpy as np

class DummyRegressor:
    def __init__(self, value=50.0):
        self._value = value
    def predict(self, X):
        return np.full((len(X),), self._value)

class DummyClassifier:
    def __init__(self):
        self.classes_ = np.array(["Low", "Medium", "High", "Critical"])
    def predict(self, X):
        return np.array(["Medium"] * len(X))
    def predict_proba(self, X):
        probs = np.tile([0.1, 0.8, 0.05, 0.05], (len(X), 1))
        return probs
