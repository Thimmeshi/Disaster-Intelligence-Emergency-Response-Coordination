"""Deterministic heuristic predictors used when trained sklearn models
are not available. These compute flood, fire and severity scores from
the provided input features so changing inputs produces different outputs.
"""
import math


def _categorize(score):
    if score < 30:
        return "Low"
    if score < 55:
        return "Medium"
    if score < 80:
        return "High"
    return "Critical"


def _scale_to_0_100(value, vmin, vmax):
    if vmax <= vmin:
        return 0.0
    x = (value - vmin) / (vmax - vmin)
    return max(0.0, min(100.0, x * 100.0))


def predict_flood(rainfall_mm, river_level_m, soil_saturation, elevation_m, drainage_capacity):
    # heuristic raw score similar to training data generation
    raw = (
        0.055 * rainfall_mm +
        6.0 * river_level_m +
        0.35 * soil_saturation -
        0.05 * elevation_m -
        28.0 * drainage_capacity
    )
    # plausible min/max based on generator ranges
    raw_min = -80.0
    raw_max = 160.0
    score = _scale_to_0_100(raw, raw_min, raw_max)
    return {"risk_score": round(score, 1), "risk_category": _categorize(score)}


def predict_fire(temperature_c, humidity_pct, wind_speed_kmh, vegetation_dryness, days_since_rain):
    raw = (
        1.1 * temperature_c -
        0.55 * humidity_pct +
        0.7 * wind_speed_kmh +
        0.6 * vegetation_dryness +
        0.4 * days_since_rain
    )
    raw_min = -60.0
    raw_max = 220.0
    score = _scale_to_0_100(raw, raw_min, raw_max)
    return {"risk_score": round(score, 1), "risk_category": _categorize(score)}


def predict_severity(population_density, infra_vulnerability, hazard_intensity,
                      historical_incidents, response_distance_km):
    raw = (
        0.009 * population_density +
        0.35 * infra_vulnerability +
        0.4 * hazard_intensity +
        1.8 * historical_incidents +
        0.3 * response_distance_km
    )
    raw_min = 0.0
    raw_max = 250.0
    score = _scale_to_0_100(raw, raw_min, raw_max)

    # map to class probabilities using distance to category centers
    centers = {"Low": 15.0, "Medium": 42.5, "High": 67.5, "Critical": 90.0}
    # compute a simple softmax over negative distance
    inv_dists = {}
    for k, c in centers.items():
        inv_dists[k] = math.exp(-abs(score - c) / 12.0)
    total = sum(inv_dists.values())
    probs = {k: inv_dists[k] / total for k in centers}
    # pick label and confidence
    label = max(probs, key=probs.get)
    confidence = probs[label]
    class_probs_pct = {k: round(v * 100.0, 1) for k, v in probs.items()}

    return {
        "severity": label,
        "confidence": round(confidence * 100.0, 1),
        "class_probabilities": class_probs_pct,
    }


def recommend_resources(severity, affected_population):
    base = {
        "Low": {"ambulances": 1, "rescue_teams": 1, "shelters": 0, "medical_kits": 20},
        "Medium": {"ambulances": 3, "rescue_teams": 2, "shelters": 1, "medical_kits": 80},
        "High": {"ambulances": 6, "rescue_teams": 4, "shelters": 3, "medical_kits": 250},
        "Critical": {"ambulances": 12, "rescue_teams": 8, "shelters": 6, "medical_kits": 600},
    }.get(severity, {"ambulances": 2, "rescue_teams": 1, "shelters": 1, "medical_kits": 50})

    pop_factor = max(1.0, affected_population / 5000.0)
    return {k: int(round(v * pop_factor)) for k, v in base.items()}
