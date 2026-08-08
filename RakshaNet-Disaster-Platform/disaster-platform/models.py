"""
Database models for the Disaster Intelligence & Emergency Response
Coordination Platform.

Uses SQLite via Flask-SQLAlchemy so the whole project runs with zero
external services -- just `pip install` and `python app.py`.
"""
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

ROLES = ["citizen", "government", "hospital", "volunteer", "admin"]


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="citizen")
    phone = db.Column(db.String(20))
    organization = db.Column(db.String(160))  # hospital name / dept / NGO
    lat = db.Column(db.Float, default=12.9716)
    lng = db.Column(db.Float, default=77.5946)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, raw):
        self.password_hash = generate_password_hash(raw)

    def check_password(self, raw):
        return check_password_hash(self.password_hash, raw)

    def to_dict(self):
        return {
            "id": self.id, "name": self.name, "email": self.email,
            "role": self.role, "organization": self.organization,
        }


class Disaster(db.Model):
    __tablename__ = "disasters"

    id = db.Column(db.Integer, primary_key=True)
    type = db.Column(db.String(30), nullable=False)   # flood, fire, cyclone, landslide, earthquake
    title = db.Column(db.String(200), nullable=False)
    state = db.Column(db.String(80))
    district = db.Column(db.String(80))
    lat = db.Column(db.Float, nullable=False)
    lng = db.Column(db.Float, nullable=False)
    severity = db.Column(db.Float, default=0)          # 0-100 AI severity score
    status = db.Column(db.String(20), default="active")  # active, contained, resolved
    affected_population = db.Column(db.Integer, default=0)
    description = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id, "type": self.type, "title": self.title,
            "state": self.state, "district": self.district,
            "lat": self.lat, "lng": self.lng, "severity": round(self.severity, 1),
            "status": self.status, "affected_population": self.affected_population,
            "description": self.description,
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M"),
        }


class Alert(db.Model):
    __tablename__ = "alerts"

    id = db.Column(db.Integer, primary_key=True)
    disaster_id = db.Column(db.Integer, db.ForeignKey("disasters.id"), nullable=True)
    level = db.Column(db.String(20), default="info")   # info, warning, critical
    message = db.Column(db.String(300), nullable=False)
    region = db.Column(db.String(120))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id, "level": self.level, "message": self.message,
            "region": self.region,
            "created_at": self.created_at.strftime("%H:%M:%S"),
        }


class Hospital(db.Model):
    __tablename__ = "hospitals"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    city = db.Column(db.String(80))
    lat = db.Column(db.Float, nullable=False)
    lng = db.Column(db.Float, nullable=False)
    total_beds = db.Column(db.Integer, default=100)
    available_beds = db.Column(db.Integer, default=40)
    icu_beds = db.Column(db.Integer, default=20)
    icu_available = db.Column(db.Integer, default=6)
    ambulances_total = db.Column(db.Integer, default=8)
    ambulances_available = db.Column(db.Integer, default=5)
    blood_units = db.Column(db.Integer, default=120)
    doctors_on_duty = db.Column(db.Integer, default=12)

    def to_dict(self):
        return {
            "id": self.id, "name": self.name, "city": self.city,
            "lat": self.lat, "lng": self.lng,
            "total_beds": self.total_beds, "available_beds": self.available_beds,
            "icu_beds": self.icu_beds, "icu_available": self.icu_available,
            "ambulances_total": self.ambulances_total,
            "ambulances_available": self.ambulances_available,
            "blood_units": self.blood_units, "doctors_on_duty": self.doctors_on_duty,
        }


class Shelter(db.Model):
    __tablename__ = "shelters"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    city = db.Column(db.String(80))
    lat = db.Column(db.Float, nullable=False)
    lng = db.Column(db.Float, nullable=False)
    capacity = db.Column(db.Integer, default=200)
    occupancy = db.Column(db.Integer, default=0)
    resources = db.Column(db.String(300), default="Food, Water, Medical Kit")

    def to_dict(self):
        return {
            "id": self.id, "name": self.name, "city": self.city,
            "lat": self.lat, "lng": self.lng, "capacity": self.capacity,
            "occupancy": self.occupancy, "resources": self.resources,
            "occupancy_pct": round(100 * self.occupancy / max(self.capacity, 1), 1),
        }


class SOSRequest(db.Model):
    __tablename__ = "sos_requests"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    name = db.Column(db.String(120))
    phone = db.Column(db.String(20))
    request_type = db.Column(db.String(30), default="rescue")  # rescue, medical, food, water, shelter
    lat = db.Column(db.Float, nullable=False)
    lng = db.Column(db.Float, nullable=False)
    people_count = db.Column(db.Integer, default=1)
    notes = db.Column(db.String(300))
    priority = db.Column(db.String(20), default="medium")  # low, medium, high, critical -- AI assigned
    status = db.Column(db.String(20), default="pending")    # pending, accepted, resolved
    volunteer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id, "name": self.name, "phone": self.phone,
            "request_type": self.request_type, "lat": self.lat, "lng": self.lng,
            "people_count": self.people_count, "notes": self.notes,
            "priority": self.priority, "status": self.status,
            "volunteer_id": self.volunteer_id,
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M"),
        }


class Resource(db.Model):
    __tablename__ = "resources"

    id = db.Column(db.Integer, primary_key=True)
    category = db.Column(db.String(40))   # ambulance, rescue_team, boat, food_kit, water_tanker
    label = db.Column(db.String(120))
    city = db.Column(db.String(80))
    lat = db.Column(db.Float, nullable=False)
    lng = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default="available")  # available, deployed, maintenance

    def to_dict(self):
        return {
            "id": self.id, "category": self.category, "label": self.label,
            "city": self.city, "lat": self.lat, "lng": self.lng, "status": self.status,
        }


class PredictionLog(db.Model):
    __tablename__ = "prediction_logs"

    id = db.Column(db.Integer, primary_key=True)
    model_used = db.Column(db.String(30))
    inputs = db.Column(db.Text)
    risk_score = db.Column(db.Float)
    risk_category = db.Column(db.String(20))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Photo(db.Model):
    __tablename__ = "photos"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    sos_id = db.Column(db.Integer, db.ForeignKey("sos_requests.id"), nullable=True)
    filename = db.Column(db.String(260), nullable=False)
    lat = db.Column(db.Float, nullable=True)
    lng = db.Column(db.Float, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "sos_id": self.sos_id,
            "filename": self.filename,
            "lat": self.lat,
            "lng": self.lng,
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M"),
        }
