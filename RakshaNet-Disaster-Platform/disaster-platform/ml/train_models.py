"""
Trains three real scikit-learn models used by the platform's AI module:

  1. Flood risk regressor   -> risk score 0-100 from rainfall/river/terrain data
  2. Fire risk regressor    -> risk score 0-100 from weather/vegetation data
  3. Severity classifier    -> Low / Medium / High / Critical, used to drive
                                the resource-allocation recommendation engine

Training data is SYNTHETIC but built from physically-plausible relationships
(e.g. flood risk rises with rainfall + river level and falls with drainage
capacity), with noise added so the models have to genuinely learn the
relationship rather than memorize a formula. This mirrors how the earlier
climate-intelligence project used simulated CSI/weather signals.

Run directly: `python ml/train_models.py`
Produces: flood_model.pkl, fire_model.pkl, severity_model.pkl, scalers.pkl
"""
import os
import numpy as np
import joblib
from sklearn.ensemble import RandomForestRegressor, GradientBoostingClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, accuracy_score

RNG = np.random.default_rng(42)
HERE = os.path.dirname(os.path.abspath(__file__))


def gen_flood_data(n=6000):
    rainfall_mm = RNG.gamma(2.2, 40, n).clip(0, 500)          # 24h rainfall
    river_level_m = RNG.normal(4, 2, n).clip(0, 15)            # meters above baseline
    soil_saturation = RNG.uniform(10, 100, n)                  # %
    elevation_m = RNG.gamma(2, 60, n).clip(0, 800)              # site elevation
    drainage_capacity = RNG.uniform(0.2, 1.0, n)                # 0=poor,1=excellent

    raw = (
        0.055 * rainfall_mm +
        6.0 * river_level_m +
        0.35 * soil_saturation -
        0.05 * elevation_m -
        28 * drainage_capacity
    )
    noise = RNG.normal(0, 6, n)
    risk = raw + noise
    risk = 100 * (risk - raw.min()) / (raw.max() - raw.min())
    risk = risk.clip(0, 100)

    X = np.column_stack([rainfall_mm, river_level_m, soil_saturation, elevation_m, drainage_capacity])
    return X, risk


def gen_fire_data(n=6000):
    temperature_c = RNG.normal(32, 6, n).clip(10, 48)
    humidity_pct = RNG.uniform(5, 95, n)
    wind_speed_kmh = RNG.gamma(2, 8, n).clip(0, 90)
    vegetation_dryness = RNG.uniform(0, 100, n)   # higher = drier fuel
    days_since_rain = RNG.gamma(2, 6, n).clip(0, 90)

    raw = (
        1.1 * temperature_c -
        0.55 * humidity_pct +
        0.7 * wind_speed_kmh +
        0.6 * vegetation_dryness +
        0.4 * days_since_rain
    )
    noise = RNG.normal(0, 6, n)
    risk = raw + noise
    risk = 100 * (risk - raw.min()) / (raw.max() - raw.min())
    risk = risk.clip(0, 100)

    X = np.column_stack([temperature_c, humidity_pct, wind_speed_kmh, vegetation_dryness, days_since_rain])
    return X, risk


def categorize(score):
    if score < 30:
        return "Low"
    if score < 55:
        return "Medium"
    if score < 80:
        return "High"
    return "Critical"


def gen_severity_data(n=6000):
    # Composite incident severity used for resource-allocation recommendations
    population_density = RNG.gamma(2, 900, n).clip(50, 12000)   # people / sq km
    infra_vulnerability = RNG.uniform(0, 100, n)                  # higher = weaker infra
    hazard_intensity = RNG.uniform(0, 100, n)                     # normalized hazard reading
    historical_incidents = RNG.poisson(3, n)                      # past 5yr incidents in area
    response_distance_km = RNG.gamma(2, 6, n).clip(0.5, 80)

    raw = (
        0.0009 * population_density * 10 +
        0.35 * infra_vulnerability +
        0.4 * hazard_intensity +
        1.8 * historical_incidents +
        0.3 * response_distance_km
    )
    noise = RNG.normal(0, 5, n)
    score = raw + noise
    score = 100 * (score - raw.min()) / (raw.max() - raw.min())
    score = score.clip(0, 100)
    labels = np.array([categorize(s) for s in score])

    X = np.column_stack([population_density, infra_vulnerability, hazard_intensity,
                          historical_incidents, response_distance_km])
    return X, labels, score


def train_and_save():
    results = {}

    # --- Flood risk regressor ---
    X, y = gen_flood_data()
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, random_state=42)
    flood_model = RandomForestRegressor(n_estimators=200, max_depth=10, random_state=42, n_jobs=-1)
    flood_model.fit(Xtr, ytr)
    mae = mean_absolute_error(yte, flood_model.predict(Xte))
    joblib.dump(flood_model, os.path.join(HERE, "flood_model.pkl"))
    results["flood_mae"] = round(mae, 2)

    # --- Fire risk regressor ---
    X, y = gen_fire_data()
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, random_state=42)
    fire_model = RandomForestRegressor(n_estimators=200, max_depth=10, random_state=42, n_jobs=-1)
    fire_model.fit(Xtr, ytr)
    mae = mean_absolute_error(yte, fire_model.predict(Xte))
    joblib.dump(fire_model, os.path.join(HERE, "fire_model.pkl"))
    results["fire_mae"] = round(mae, 2)

    # --- Severity classifier (drives resource-allocation engine) ---
    X, y, _ = gen_severity_data()
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
    sev_model = GradientBoostingClassifier(n_estimators=150, max_depth=3, random_state=42)
    sev_model.fit(Xtr, ytr)
    acc = accuracy_score(yte, sev_model.predict(Xte))
    joblib.dump(sev_model, os.path.join(HERE, "severity_model.pkl"))
    results["severity_accuracy"] = round(acc, 3)

    return results


if __name__ == "__main__":
    metrics = train_and_save()
    print("Training complete.")
    for k, v in metrics.items():
        print(f"  {k}: {v}")
