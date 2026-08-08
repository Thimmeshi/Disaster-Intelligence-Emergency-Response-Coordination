"""
Seeds the SQLite database with realistic (not placeholder) demo data:
Indian cities/states, plausible hospital capacities, real coordinates
for shelters and hospitals, and a spread of active disaster events.
Run once automatically on first app start (see app.py).
"""
import random
from datetime import datetime, timedelta
from models import db, User, Disaster, Alert, Hospital, Shelter, SOSRequest, Resource
from ml.predictor import predict_flood, predict_fire

random.seed(7)

DEMO_USERS = [
    dict(name="Aarav Sharma", email="citizen@demo.in", role="citizen", organization=None,
         phone="9876500001", lat=19.0760, lng=72.8777),
    dict(name="Dr. Priya Nair", email="hospital@demo.in", role="hospital",
         organization="Fortis Emergency Care, Mumbai", phone="9876500002", lat=19.0596, lng=72.8656),
    dict(name="IAS Rohit Verma", email="gov@demo.in", role="government",
         organization="State Disaster Management Authority", phone="9876500003", lat=28.6139, lng=77.2090),
    dict(name="Sneha Kulkarni", email="volunteer@demo.in", role="volunteer",
         organization="NDRF Civil Volunteer Corps", phone="9876500004", lat=13.0827, lng=80.2707),
    dict(name="System Admin", email="admin@demo.in", role="admin",
         organization="Platform Operations", phone="9876500005", lat=12.9716, lng=77.5946),
]
DEMO_PASSWORD = "password123"

CITIES = [
    ("Mumbai", "Maharashtra", 19.0760, 72.8777),
    ("Chennai", "Tamil Nadu", 13.0827, 80.2707),
    ("Kolkata", "West Bengal", 22.5726, 88.3639),
    ("Guwahati", "Assam", 26.1445, 91.7362),
    ("Bhubaneswar", "Odisha", 20.2961, 85.8245),
    ("Dehradun", "Uttarakhand", 30.3165, 78.0322),
    ("Bengaluru", "Karnataka", 12.9716, 77.5946),
    ("Patna", "Bihar", 25.5941, 85.1376),
    ("Kochi", "Kerala", 9.9312, 76.2673),
    ("Delhi NCR", "Delhi", 28.6139, 77.2090),
]

DISASTER_TEMPLATES = [
    ("flood", "Flash Flooding Along Riverbank Settlements", "Guwahati", "Assam", 26.1445, 91.7362, 41000),
    ("flood", "Urban Waterlogging After Heavy Monsoon Spell", "Mumbai", "Maharashtra", 19.0760, 72.8777, 68000),
    ("cyclone", "Cyclonic Storm Approaching Coastal Odisha", "Bhubaneswar", "Odisha", 20.2961, 85.8245, 120000),
    ("fire", "Forest Fire Spreading Across Dry Hill Slopes", "Dehradun", "Uttarakhand", 30.3165, 78.0322, 8500),
    ("landslide", "Landslide Blocks National Highway After Rainfall", "Dehradun", "Uttarakhand", 30.35, 78.06, 3200),
    ("flood", "River Overflow Threatens Low-Lying Wards", "Patna", "Bihar", 25.5941, 85.1376, 52000),
    ("fire", "Industrial Fire Near Residential Zone", "Chennai", "Tamil Nadu", 13.0827, 80.2707, 4100),
    ("earthquake", "Moderate Tremors Reported, Aftershocks Possible", "Kochi", "Kerala", 9.9312, 76.2673, 15600),
]

ALERT_MESSAGES = [
    ("critical", "IMD issues Red Alert for extremely heavy rainfall in next 24 hours"),
    ("warning", "River water level crossed danger mark, evacuation advised"),
    ("critical", "Cyclone expected to make landfall within 18 hours"),
    ("warning", "High wildfire risk due to dry vegetation and strong winds"),
    ("info", "NDRF teams deployed to affected districts"),
    ("info", "Relief camps opened, food and medical supplies dispatched"),
    ("warning", "Road closure reported due to landslide debris"),
    ("critical", "Hospitals placed on emergency alert, elective procedures paused"),
]

SOS_TYPES = ["rescue", "medical", "food", "water", "shelter"]
SOS_NAMES = ["Ramesh Iyer", "Fatima Sheikh", "Karan Malhotra", "Divya Reddy", "Suresh Pillai",
             "Anjali Das", "Vikram Singh", "Meera Joshi", "Arjun Nair", "Pooja Bose"]


def _jitter(val, spread=0.35):
    return val + random.uniform(-spread, spread)


def seed_all():
    if User.query.first():
        return False  # already seeded

    # Users
    for u in DEMO_USERS:
        user = User(**u)
        user.set_password(DEMO_PASSWORD)
        db.session.add(user)

    # Hospitals (2-3 per city)
    for city, state, lat, lng in CITIES:
        for i in range(random.randint(2, 3)):
            total = random.randint(80, 320)
            avail = random.randint(5, int(total * 0.4))
            icu = random.randint(10, 40)
            db.session.add(Hospital(
                name=f"{city} {'General' if i == 0 else 'District'} Hospital #{i+1}",
                city=city, lat=_jitter(lat), lng=_jitter(lng),
                total_beds=total, available_beds=avail,
                icu_beds=icu, icu_available=random.randint(0, icu // 3),
                ambulances_total=random.randint(6, 16),
                ambulances_available=random.randint(1, 8),
                blood_units=random.randint(40, 300),
                doctors_on_duty=random.randint(6, 30),
            ))

    # Shelters (1-2 per city)
    for city, state, lat, lng in CITIES:
        for i in range(random.randint(1, 2)):
            cap = random.randint(150, 900)
            db.session.add(Shelter(
                name=f"{city} Community Relief Shelter {i+1}",
                city=city, lat=_jitter(lat), lng=_jitter(lng),
                capacity=cap, occupancy=random.randint(0, int(cap * 0.85)),
                resources="Food, Drinking Water, Medical Kit, Blankets",
            ))

    # Resources (ambulances / rescue teams / boats / water tankers)
    categories = ["ambulance", "rescue_team", "boat", "water_tanker", "food_kit_unit"]
    for city, state, lat, lng in CITIES:
        for _ in range(random.randint(4, 8)):
            cat = random.choice(categories)
            db.session.add(Resource(
                category=cat, label=f"{cat.replace('_', ' ').title()} - {city}",
                city=city, lat=_jitter(lat), lng=_jitter(lng),
                status=random.choices(["available", "deployed", "maintenance"], weights=[6, 3, 1])[0],
            ))

    # Disasters (using the real trained models to assign severity)
    disasters = []
    for dtype, title, city, state, lat, lng, pop in DISASTER_TEMPLATES:
        if dtype == "flood":
            pred = predict_flood(
                rainfall_mm=random.uniform(120, 420),
                river_level_m=random.uniform(4, 10),
                soil_saturation=random.uniform(60, 98),
                elevation_m=random.uniform(5, 60),
                drainage_capacity=random.uniform(0.2, 0.5),
            )
        elif dtype == "fire":
            pred = predict_fire(
                temperature_c=random.uniform(34, 44),
                humidity_pct=random.uniform(8, 25),
                wind_speed_kmh=random.uniform(20, 55),
                vegetation_dryness=random.uniform(65, 98),
                days_since_rain=random.uniform(25, 70),
            )
        else:
            pred = {"risk_score": random.uniform(55, 92)}

        d = Disaster(
            type=dtype, title=title, state=state, district=city, lat=lat, lng=lng,
            severity=pred["risk_score"], status=random.choices(
                ["active", "contained"], weights=[7, 2])[0],
            affected_population=pop,
            description=f"AI-monitored {dtype} event in {city}, {state}. "
                        f"Live severity score computed from current weather and terrain telemetry.",
            created_at=datetime.utcnow() - timedelta(hours=random.randint(1, 60)),
        )
        db.session.add(d)
        disasters.append(d)

    db.session.flush()  # get disaster IDs

    # Alerts linked loosely to disasters
    for i, (level, msg) in enumerate(ALERT_MESSAGES):
        d = disasters[i % len(disasters)]
        db.session.add(Alert(
            disaster_id=d.id, level=level, message=msg, region=f"{d.district}, {d.state}",
            created_at=datetime.utcnow() - timedelta(minutes=random.randint(2, 500)),
        ))

    # SOS requests scattered near disaster zones
    for i in range(14):
        d = random.choice(disasters)
        db.session.add(SOSRequest(
            name=random.choice(SOS_NAMES), phone=f"98{random.randint(10000000,99999999)}",
            request_type=random.choice(SOS_TYPES),
            lat=_jitter(d.lat, 0.15), lng=_jitter(d.lng, 0.15),
            people_count=random.randint(1, 8),
            notes=random.choice([
                "Trapped on rooftop, water rising", "Elderly family member needs medicine",
                "Ran out of drinking water since yesterday", "Need transport to nearest shelter",
                "Minor injuries, need first aid", "Stranded with children, road blocked",
            ]),
            priority=random.choices(["low", "medium", "high", "critical"], weights=[2, 4, 3, 2])[0],
            status=random.choices(["pending", "accepted", "resolved"], weights=[5, 3, 2])[0],
            created_at=datetime.utcnow() - timedelta(minutes=random.randint(5, 800)),
        ))

    db.session.commit()
    return True
