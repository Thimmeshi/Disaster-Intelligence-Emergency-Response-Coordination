import joblib
import os
from ml.dummy_models import DummyRegressor, DummyClassifier

HERE = os.path.dirname(os.path.abspath(__file__))

# dump dummy models using classes defined in ml.dummy_models
joblib.dump(DummyRegressor(55.3), os.path.join(HERE, 'flood_model.pkl'))
joblib.dump(DummyRegressor(62.7), os.path.join(HERE, 'fire_model.pkl'))
joblib.dump(DummyClassifier(), os.path.join(HERE, 'severity_model.pkl'))
print('Dummy model files created in', HERE)
