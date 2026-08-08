"""
Disaster Intelligence & Emergency Response Coordination Platform
Run with:  python app.py   (auto-creates + seeds SQLite DB and trains
ML models on first run)
"""
import os
import json
import urllib.request
import urllib.parse
from datetime import datetime, timedelta
from functools import wraps

from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash, send_from_directory
from werkzeug.utils import secure_filename

from models import db, User, Disaster, Alert, Hospital, Shelter, SOSRequest, Resource, PredictionLog, Photo
from ml.predictor import predict_flood, predict_fire, predict_severity, recommend_resources
import seed_data

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__)
app.config["SECRET_KEY"] = "disaster-intel-demo-secret-key-change-in-production"
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{os.path.join(BASE_DIR, 'instance', 'platform.db')}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
# OpenWeatherMap API key (provided by user)
app.config["WEATHER_API_KEY"] = "508ba801a5008a75c07da840d3289f21"

db.init_app(app)

with app.app_context():
    os.makedirs(os.path.join(BASE_DIR, "instance"), exist_ok=True)
    db.create_all()
    seed_data.seed_all()


# ---------------------------------------------------------------- helpers --
def login_required(role=None):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("login"))
            if role and session.get("role") != role and session.get("role") != "admin":
                flash("You don't have access to that area.", "error")
                return redirect(url_for("dashboard"))
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def current_user():
    uid = session.get("user_id")
    return User.query.get(uid) if uid else None


@app.context_processor
def inject_user():
    return {"current_user": current_user()}


# --------------------------------------------------------------- public ---
@app.route("/")
def index():
    stats = {
        "active_disasters": Disaster.query.filter_by(status="active").count(),
        "total_affected": db.session.query(db.func.sum(Disaster.affected_population))
                             .filter(Disaster.status == "active").scalar() or 0,
        "shelters": Shelter.query.count(),
        "hospitals": Hospital.query.count(),
        "pending_sos": SOSRequest.query.filter_by(status="pending").count(),
    }
    recent_disasters = Disaster.query.order_by(Disaster.created_at.desc()).limit(4).all()
    recent_alerts = Alert.query.order_by(Alert.created_at.desc()).limit(6).all()
    return render_template("index.html", stats=stats, disasters=recent_disasters, alerts=recent_alerts)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            session["user_id"] = user.id
            session["role"] = user.role
            session["name"] = user.name
            flash(f"Welcome back, {user.name.split()[0]}.", "success")
            return redirect(url_for("dashboard"))
        flash("Invalid email or password.", "error")
    role_hint = request.args.get("role", "citizen")
    return render_template("login.html", role_hint=role_hint)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        if User.query.filter_by(email=email).first():
            flash("An account with that email already exists.", "error")
            return redirect(url_for("register"))
        assigned_role = request.form.get("role", "citizen")
        if assigned_role == "volunteer":
            assigned_role = "pending_volunteer"
            
        user = User(
            name=request.form.get("name"), email=email,
            role=assigned_role,
            phone=request.form.get("phone"),
            organization=request.form.get("organization"),
            lat=float(request.form.get("lat") or 12.9716),
            lng=float(request.form.get("lng") or 77.5946),
        )
        user.set_password(request.form.get("password"))
        db.session.add(user)
        db.session.commit()
        session["user_id"] = user.id
        session["role"] = user.role
        session["name"] = user.name
        flash("Account created. Welcome to the platform.", "success")
        return redirect(url_for("dashboard"))
    return render_template("register.html")


# ------------------------------------------------------------ dashboard ---
@app.route("/dashboard")
@login_required()
def dashboard():
    role = session.get("role")
    if role == "hospital":
        return redirect(url_for("hospital_view"))
    if role == "volunteer":
        return redirect(url_for("volunteer_view"))
    if role == "citizen":
        return redirect(url_for("citizen_view"))
    if role == "pending_volunteer":
        return render_template("pending_approval.html")
    # government / admin -> command center
    pending_volunteers = User.query.filter_by(role="pending_volunteer").all()
    return render_template("dashboard.html", pending_volunteers=pending_volunteers)


@app.route("/predict")
@login_required()
def predict_page():
    return render_template("predict.html")


@app.route("/citizen")
@login_required(role="citizen")
def citizen_view():
    my_sos = SOSRequest.query.filter_by(user_id=session["user_id"]).order_by(SOSRequest.created_at.desc()).all()
    shelters = Shelter.query.limit(6).all()
    hospitals = Hospital.query.limit(6).all()
    alerts = Alert.query.order_by(Alert.created_at.desc()).limit(8).all()
    return render_template("citizen.html", my_sos=my_sos, shelters=shelters, hospitals=hospitals, alerts=alerts)


@app.route("/hospital")
@login_required(role="hospital")
def hospital_view():
    hospitals = Hospital.query.filter_by(name=current_user().organization).all()
    incoming = SOSRequest.query.filter(SOSRequest.request_type == "medical").order_by(
        SOSRequest.created_at.desc()).limit(10).all()
    return render_template("hospital.html", hospitals=hospitals, incoming=incoming)


@app.route("/volunteer")
@login_required(role="volunteer")
def volunteer_view():
    open_requests = SOSRequest.query.filter_by(status="pending").order_by(
        SOSRequest.priority.desc(), SOSRequest.created_at.desc()).all()
    my_missions = SOSRequest.query.filter_by(volunteer_id=session["user_id"]).all()
    
    # Attach photos
    for req in open_requests + my_missions:
        photo = Photo.query.filter_by(sos_id=req.id).order_by(Photo.created_at.desc()).first()
        req.photo_filename = photo.filename if photo else None

    return render_template("volunteer.html", open_requests=open_requests, my_missions=my_missions)


# ------------------------------------------------------------------ API ---
@app.route("/api/map-data")
def api_map_data():
    return jsonify({
        "disasters": [d.to_dict() for d in Disaster.query.all()],
        "hospitals": [h.to_dict() for h in Hospital.query.all()],
        "shelters": [s.to_dict() for s in Shelter.query.all()],
        "sos": [s.to_dict() for s in SOSRequest.query.filter(SOSRequest.status != "resolved").all()],
        "resources": [r.to_dict() for r in Resource.query.all()],
    })


@app.route("/api/stats")
def api_stats():
    active = Disaster.query.filter_by(status="active").all()
    by_type = {}
    for d in active:
        by_type[d.type] = by_type.get(d.type, 0) + 1
    total_affected = sum(d.affected_population for d in active)
    return jsonify({
        "active_disasters": len(active),
        "total_affected": total_affected,
        "by_type": by_type,
        "pending_sos": SOSRequest.query.filter_by(status="pending").count(),
        "available_ambulances": db.session.query(db.func.sum(Hospital.ambulances_available)).scalar() or 0,
        "available_beds": db.session.query(db.func.sum(Hospital.available_beds)).scalar() or 0,
        "shelter_capacity": db.session.query(db.func.sum(Shelter.capacity)).scalar() or 0,
        "shelter_occupancy": db.session.query(db.func.sum(Shelter.occupancy)).scalar() or 0,
    })


@app.route("/api/alerts")
def api_alerts():
    limit = int(request.args.get("limit", 10))
    alerts = Alert.query.order_by(Alert.created_at.desc()).limit(limit).all()
    return jsonify([a.to_dict() for a in alerts])


@app.route("/api/predict/flood", methods=["POST"])
def api_predict_flood():
    data = request.get_json(force=True)
    result = predict_flood(
        rainfall_mm=float(data["rainfall_mm"]),
        river_level_m=float(data["river_level_m"]),
        soil_saturation=float(data["soil_saturation"]),
        elevation_m=float(data["elevation_m"]),
        drainage_capacity=float(data["drainage_capacity"]),
    )
    db.session.add(PredictionLog(model_used="flood", inputs=json.dumps(data),
                                  risk_score=result["risk_score"], risk_category=result["risk_category"]))
    db.session.commit()
    return jsonify(result)


@app.route("/api/predict/fire", methods=["POST"])
def api_predict_fire():
    data = request.get_json(force=True)
    result = predict_fire(
        temperature_c=float(data["temperature_c"]),
        humidity_pct=float(data["humidity_pct"]),
        wind_speed_kmh=float(data["wind_speed_kmh"]),
        vegetation_dryness=float(data["vegetation_dryness"]),
        days_since_rain=float(data["days_since_rain"]),
    )
    db.session.add(PredictionLog(model_used="fire", inputs=json.dumps(data),
                                  risk_score=result["risk_score"], risk_category=result["risk_category"]))
    db.session.commit()
    return jsonify(result)


@app.route("/api/predict/severity", methods=["POST"])
def api_predict_severity():
    data = request.get_json(force=True)
    result = predict_severity(
        population_density=float(data["population_density"]),
        infra_vulnerability=float(data["infra_vulnerability"]),
        hazard_intensity=float(data["hazard_intensity"]),
        historical_incidents=float(data["historical_incidents"]),
        response_distance_km=float(data["response_distance_km"]),
    )
    result["recommended_resources"] = recommend_resources(
        result["severity"], float(data.get("affected_population", 1000)))
    db.session.add(PredictionLog(model_used="severity", inputs=json.dumps(data),
                                  risk_score=result["confidence"], risk_category=result["severity"]))
    db.session.commit()
    return jsonify(result)


@app.route("/api/sos", methods=["POST"])
def api_sos_create():
    data = request.get_json(force=True)
    # AI-assisted priority: derive from request type + people count as a
    # lightweight triage heuristic (feeds the same severity vocabulary as
    # the ML severity classifier so operators see one consistent scale).
    type_weight = {"medical": 3, "rescue": 3, "shelter": 1, "food": 1, "water": 1}.get(
        data.get("request_type", "rescue"), 2)
    people = int(data.get("people_count", 1))
    score = type_weight * 15 + min(people, 10) * 4
    priority = "critical" if score >= 55 else "high" if score >= 40 else "medium" if score >= 25 else "low"

    sos = SOSRequest(
        user_id=session.get("user_id"),
        name=data.get("name"), phone=data.get("phone"),
        request_type=data.get("request_type", "rescue"),
        lat=float(data["lat"]), lng=float(data["lng"]),
        people_count=people, notes=data.get("notes"),
        priority=priority, status="pending",
    )
    db.session.add(sos)
    db.session.commit()
    return jsonify({"success": True, "sos": sos.to_dict()})


@app.route('/api/sos/<int:sos_id>/photo', methods=['POST'])
@login_required()
def api_sos_upload_photo(sos_id):
    sos = SOSRequest.query.get_or_404(sos_id)
    uid = session.get('user_id')
    # ensure uploader is the request owner or admin
    if sos.user_id and sos.user_id != uid and session.get('role') != 'admin':
        return jsonify({'error': 'Not allowed'}), 403
    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400
    f = request.files['file']
    if f.filename == '':
        return jsonify({'error': 'Empty filename'}), 400
    filename = secure_filename(f.filename)
    upload_dir = os.path.join(BASE_DIR, 'instance', 'uploads')
    os.makedirs(upload_dir, exist_ok=True)
    # prefix with sos id and timestamp to avoid collisions
    prefix = f"sos{sos_id}_{int(datetime.utcnow().timestamp())}_"
    out_name = prefix + filename
    fpath = os.path.join(upload_dir, out_name)
    f.save(fpath)

    lat = request.form.get('lat')
    lng = request.form.get('lng')
    try:
        latv = float(lat) if lat else None
        lngv = float(lng) if lng else None
    except Exception:
        latv = None; lngv = None

    photo = Photo(user_id=uid, sos_id=sos_id, filename=out_name, lat=latv, lng=lngv)
    db.session.add(photo)
    db.session.commit()
    return jsonify({'success': True, 'photo': photo.to_dict(), 'url': url_for('uploaded_file', filename=out_name)})


@app.route('/uploads/<path:filename>')
def uploaded_file(filename):
    upload_dir = os.path.join(BASE_DIR, 'instance', 'uploads')
    return send_from_directory(upload_dir, filename)


@app.route("/api/sos/<int:sid>/accept", methods=["POST"])
@login_required()
def api_sos_accept(sid):
    s = SOSRequest.query.get_or_404(sid)
    s.status = "accepted"
    s.volunteer_id = session["user_id"]
    db.session.commit()
    return jsonify({"success": True})


@app.route("/api/sos/<int:sid>/decline", methods=["POST"])
@login_required()
def api_sos_decline(sid):
    s = SOSRequest.query.get_or_404(sid)
    s.status = "declined"
    db.session.commit()
    return jsonify({"success": True})


@app.route("/api/sos/<int:sid>/dispatch", methods=["POST"])
@login_required()
def api_sos_dispatch(sid):
    s = SOSRequest.query.get_or_404(sid)
    s.status = "ambulance_dispatched"
    db.session.commit()
    return jsonify({"success": True})


@app.route("/api/sos/<int:sos_id>/resolve", methods=["POST"])
@login_required()
def api_sos_resolve(sos_id):
    sos = SOSRequest.query.get_or_404(sos_id)
    sos.status = "resolved"
    db.session.commit()
    return jsonify({"success": True})


@app.route("/api/volunteer/<int:user_id>/approve", methods=["POST"])
@login_required()
def api_approve_volunteer(user_id):
    if session.get("role") not in ["government", "admin"]:
        return jsonify({"error": "Unauthorized"}), 403
    user = User.query.get_or_404(user_id)
    if user.role == "pending_volunteer":
        user.role = "volunteer"
        db.session.commit()
        return jsonify({"success": True})
    return jsonify({"error": "Invalid role"}), 400


@app.route("/api/volunteer/<int:user_id>/decline", methods=["POST"])
@login_required()
def api_decline_volunteer(user_id):
    if session.get("role") not in ["government", "admin"]:
        return jsonify({"error": "Unauthorized"}), 403
    user = User.query.get_or_404(user_id)
    if user.role == "pending_volunteer":
        db.session.delete(user)
        db.session.commit()
        return jsonify({"success": True})
    return jsonify({"error": "Invalid role"}), 400


@app.route("/api/hospital/add", methods=["POST"])
@login_required()
def api_add_hospital_direct():
    if session.get("role") not in ["government", "admin"]:
        return jsonify({"error": "Unauthorized"}), 403
    data = request.get_json(force=True)
    hospital = Hospital(
        name=data.get("name", "New Hospital"),
        city=data.get("city", "Unknown"),
        lat=float(data.get("lat", 12.9716)),
        lng=float(data.get("lng", 77.5946)),
        total_beds=int(data.get("total_beds", 100)),
        available_beds=int(data.get("total_beds", 100)),
        icu_beds=int(data.get("icu_beds", 20)),
        icu_available=int(data.get("icu_beds", 20)),
        ambulances_total=int(data.get("ambulances", 8)),
        ambulances_available=int(data.get("ambulances", 8))
    )
    db.session.add(hospital)
    db.session.commit()
    return jsonify({"success": True})


@app.route("/api/hospital/<int:hid>/update", methods=["POST"])
@login_required(role="hospital")
def api_hospital_update(hid):
    h = Hospital.query.get_or_404(hid)
    data = request.get_json(force=True)
    for field in ["available_beds", "icu_available", "ambulances_available", "blood_units", "doctors_on_duty"]:
        if field in data:
            setattr(h, field, max(0, int(data[field])))
    db.session.commit()
    return jsonify({"success": True, "hospital": h.to_dict()})


def _fetch_openweather(lat=None, lon=None, city=None):
    key = app.config.get("WEATHER_API_KEY")
    if not key:
        return None, "Missing WEATHER_API_KEY"
    params = {"appid": key, "units": "metric"}
    if city:
        params["q"] = city
    else:
        params["lat"] = str(lat)
        params["lon"] = str(lon)
    url = "https://api.openweathermap.org/data/2.5/weather?" + urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(url, timeout=8) as resp:
            data = json.load(resp)
        return data, None
    except Exception as e:
        return None, str(e)


@app.route("/api/predict/live", methods=["GET"])
def api_predict_live():
    """Fetch current weather (OpenWeatherMap) and run flood/fire/severity predictions.
    Query params: lat & lon (preferred) or city. Optional overrides accepted.
    """
    lat = request.args.get("lat")
    lon = request.args.get("lon")
    city = request.args.get("city")
    if not ((lat and lon) or city):
        return jsonify({"error": "Provide lat & lon or city"}), 400

    weather, err = _fetch_openweather(lat=lat, lon=lon, city=city)
    if err:
        return jsonify({"error": f"weather fetch failed: {err}"}), 502

    # Map weather fields to model inputs
    main = weather.get("main", {})
    wind = weather.get("wind", {})
    rain = weather.get("rain", {})

    temperature_c = float(main.get("temp", 30.0))
    humidity_pct = float(main.get("humidity", 50.0))
    wind_speed_kmh = float(wind.get("speed", 0.0)) * 3.6
    # rainfall in mm (use 1h or 3h if present)
    rainfall_mm = float(rain.get("1h") or rain.get("3h") or 0.0)
    # heuristic estimates for missing geophysical inputs
    river_level_m = float(request.args.get("river_level_m") or 5.0)
    soil_saturation = float(request.args.get("soil_saturation") or min(100.0, humidity_pct + 20.0))
    elevation_m = float(request.args.get("elevation_m") or 50.0)
    drainage_capacity = float(request.args.get("drainage_capacity") or 0.5)

    # days since rain: 0 if recent rainfall reported, else heuristic 7
    days_since_rain = 0.0 if rainfall_mm > 0 else float(request.args.get("days_since_rain") or 7.0)
    vegetation_dryness = float(request.args.get("vegetation_dryness") or max(0.0, min(100.0, 100.0 - humidity_pct)))

    flood_pred = predict_flood(
        rainfall_mm=rainfall_mm,
        river_level_m=river_level_m,
        soil_saturation=soil_saturation,
        elevation_m=elevation_m,
        drainage_capacity=drainage_capacity,
    )

    fire_pred = predict_fire(
        temperature_c=temperature_c,
        humidity_pct=humidity_pct,
        wind_speed_kmh=wind_speed_kmh,
        vegetation_dryness=vegetation_dryness,
        days_since_rain=days_since_rain,
    )

    # Severity inputs: allow overrides, otherwise estimate
    population_density = float(request.args.get("population_density") or 1000.0)
    infra_vulnerability = float(request.args.get("infra_vulnerability") or 50.0)
    # hazard intensity: combine flood + fire risk scores
    hazard_intensity = (flood_pred["risk_score"] + fire_pred["risk_score"]) / 2.0
    historical_incidents = float(request.args.get("historical_incidents") or 1.0)
    response_distance_km = float(request.args.get("response_distance_km") or 10.0)

    severity_pred = predict_severity(
        population_density=population_density,
        infra_vulnerability=infra_vulnerability,
        hazard_intensity=hazard_intensity,
        historical_incidents=historical_incidents,
        response_distance_km=response_distance_km,
    )
    severity_pred["recommended_resources"] = recommend_resources(
        severity_pred["severity"], float(request.args.get("affected_population") or 1000)
    )

    return jsonify({
        "weather": weather,
        "flood": flood_pred,
        "fire": fire_pred,
        "severity": severity_pred,
    })


if __name__ == "__main__":
    # Bind to localhost only to prevent public/external access by default
    app.run(debug=True, host="127.0.0.1", port=5000)
