#!/usr/bin/env python3
"""
AutoInsight — Synthetic Seed Data Generator
============================================
Generates realistic Indian automobile dealership data with intentionally
planted ML-detectable patterns:

  1. Seasonal peaks   — sales spike in March (FY-end) and October (festive)
  2. Spending clusters — 3 natural customer tiers (budget / mid / premium)
  3. Anomalies         — 5 flagged sale transactions + 2 service anomalies

Output: seed.sql  (INSERT statements in FK-safe order)

ZERO external dependencies — uses only Python stdlib.

Usage:
    python generate_seed_data.py          # writes seed.sql in current dir
    python generate_seed_data.py -o out/  # writes to out/seed.sql

Deterministic: seeded at 42 so every run produces the same file.
"""

from __future__ import annotations

import argparse
import os
import random
import string
from calendar import monthrange
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
SEED = 42
random.seed(SEED)

NUM_SALESPERSONS = 15
NUM_CUSTOMERS = 500
NUM_VEHICLES = 200
NUM_SALES = 800
NUM_SERVICES = 600
NUM_INVENTORY_LOGS = 400
NUM_LEADS = 1200
NUM_EXPENSES = 300

DATE_START = date(2022, 1, 1)
DATE_END = date(2024, 12, 31)

# ---------------------------------------------------------------------------
# Indian name pools (no Faker needed)
# ---------------------------------------------------------------------------
FIRST_NAMES_MALE = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh",
    "Ayaan", "Krishna", "Ishaan", "Shaurya", "Atharva", "Advait", "Dhruv",
    "Kabir", "Ritvik", "Aarush", "Kian", "Darsh", "Veer", "Rajesh",
    "Suresh", "Mahesh", "Vikram", "Rohan", "Amit", "Nikhil", "Rahul",
    "Sanjay", "Deepak", "Ankit", "Pradeep", "Manish", "Gaurav", "Karan",
    "Pankaj", "Sachin", "Ajay", "Vijay", "Ashish", "Harish", "Naveen",
    "Tarun", "Varun", "Kunal", "Akash", "Mohit", "Ravi", "Harsh", "Yash",
]

FIRST_NAMES_FEMALE = [
    "Saanvi", "Aanya", "Aadhya", "Aaradhya", "Ananya", "Pari", "Anika",
    "Navya", "Diya", "Myra", "Sara", "Ira", "Ahana", "Kiara", "Tara",
    "Priya", "Neha", "Pooja", "Sneha", "Divya", "Anjali", "Sunita",
    "Kavita", "Meera", "Nisha", "Swati", "Rekha", "Simran", "Tanvi",
    "Ritu", "Pallavi", "Shweta", "Archana", "Bharti", "Komal", "Rashmi",
    "Vandana", "Mansi", "Kajal", "Isha", "Shruti", "Megha", "Garima",
    "Lata", "Geeta", "Suman", "Ritika", "Ankita", "Bhavna", "Jyoti",
]

LAST_NAMES = [
    "Sharma", "Verma", "Gupta", "Singh", "Kumar", "Patel", "Shah",
    "Joshi", "Agarwal", "Mehta", "Chopra", "Malhotra", "Kapoor", "Jain",
    "Reddy", "Rao", "Nair", "Menon", "Iyer", "Pillai", "Das", "Bose",
    "Chatterjee", "Banerjee", "Mukherjee", "Ghosh", "Sengupta", "Sinha",
    "Mishra", "Tiwari", "Dubey", "Pandey", "Thakur", "Chauhan", "Yadav",
    "Saxena", "Bhatt", "Kulkarni", "Deshmukh", "Patil", "Shinde",
    "Chaudhary", "Rajput", "Bhat", "Hegde", "Kaur", "Ahuja", "Khanna",
    "Arora", "Sethi",
]

EMAIL_PROVIDERS = [
    "gmail.com", "yahoo.co.in", "outlook.com", "rediffmail.com",
    "hotmail.com", "yahoo.com",
]

INDIAN_CITIES = [
    "New Delhi", "Mumbai", "Bengaluru", "Chennai", "Hyderabad",
    "Pune", "Kolkata", "Ahmedabad", "Jaipur", "Lucknow",
    "Chandigarh", "Noida", "Gurugram", "Faridabad", "Ghaziabad",
    "Indore", "Bhopal", "Nagpur", "Surat", "Vadodara",
]

STATES_FOR_CITY = {
    "New Delhi": "Delhi", "Noida": "Uttar Pradesh", "Gurugram": "Haryana",
    "Faridabad": "Haryana", "Ghaziabad": "Uttar Pradesh",
    "Mumbai": "Maharashtra", "Pune": "Maharashtra", "Nagpur": "Maharashtra",
    "Bengaluru": "Karnataka", "Chennai": "Tamil Nadu", "Hyderabad": "Telangana",
    "Kolkata": "West Bengal", "Ahmedabad": "Gujarat", "Surat": "Gujarat",
    "Vadodara": "Gujarat", "Jaipur": "Rajasthan", "Lucknow": "Uttar Pradesh",
    "Chandigarh": "Chandigarh", "Indore": "Madhya Pradesh",
    "Bhopal": "Madhya Pradesh",
}

# ---------------------------------------------------------------------------
# Indian automobile catalogue
# ---------------------------------------------------------------------------
VEHICLE_CATALOGUE: list[dict[str, Any]] = [
    # Budget tier  (4-10 lakh)
    {"make": "Maruti Suzuki", "model": "Alto K10",       "variants": ["Std", "VXi", "VXi+"],                  "fuel": ["petrol", "cng"],    "price_range": (400000, 550000),   "tier": "budget"},
    {"make": "Maruti Suzuki", "model": "WagonR",         "variants": ["LXi", "VXi", "ZXi", "ZXi+"],           "fuel": ["petrol", "cng"],    "price_range": (550000, 750000),   "tier": "budget"},
    {"make": "Maruti Suzuki", "model": "Swift",          "variants": ["LXi", "VXi", "ZXi", "ZXi+"],           "fuel": ["petrol"],           "price_range": (600000, 900000),   "tier": "budget"},
    {"make": "Maruti Suzuki", "model": "Baleno",         "variants": ["Sigma", "Delta", "Zeta", "Alpha"],      "fuel": ["petrol"],           "price_range": (650000, 980000),   "tier": "budget"},
    {"make": "Hyundai",       "model": "Grand i10 Nios", "variants": ["Era", "Magna", "Sportz", "Asta"],       "fuel": ["petrol", "cng"],    "price_range": (550000, 800000),   "tier": "budget"},
    {"make": "Hyundai",       "model": "i20",            "variants": ["Magna", "Sportz", "Asta", "Asta(O)"],   "fuel": ["petrol"],           "price_range": (700000, 1100000),  "tier": "budget"},
    {"make": "Tata",          "model": "Tiago",          "variants": ["XE", "XM", "XT", "XZ", "XZ+"],         "fuel": ["petrol", "cng"],    "price_range": (550000, 800000),   "tier": "budget"},
    {"make": "Tata",          "model": "Altroz",         "variants": ["XE", "XM", "XT", "XZ", "XZ+"],         "fuel": ["petrol", "diesel"], "price_range": (650000, 1050000),  "tier": "budget"},
    # Mid tier  (10-20 lakh)
    {"make": "Maruti Suzuki", "model": "Brezza",         "variants": ["LXi", "VXi", "ZXi", "ZXi+"],           "fuel": ["petrol"],           "price_range": (800000, 1400000),  "tier": "mid"},
    {"make": "Hyundai",       "model": "Creta",          "variants": ["E", "EX", "S", "SX", "SX(O)"],         "fuel": ["petrol", "diesel"], "price_range": (1100000, 2000000), "tier": "mid"},
    {"make": "Hyundai",       "model": "Venue",          "variants": ["E", "S", "S+", "SX", "SX(O)"],         "fuel": ["petrol"],           "price_range": (770000, 1350000),  "tier": "mid"},
    {"make": "Tata",          "model": "Nexon",          "variants": ["Smart", "Pure", "Creative", "Fearless"],"fuel": ["petrol", "diesel"], "price_range": (800000, 1500000),  "tier": "mid"},
    {"make": "Tata",          "model": "Harrier",        "variants": ["Smart", "Pure", "Adventure", "Fearless"],"fuel": ["diesel"],          "price_range": (1500000, 2500000), "tier": "mid"},
    {"make": "Mahindra",      "model": "XUV300",         "variants": ["W4", "W6", "W8", "W8(O)"],             "fuel": ["petrol", "diesel"], "price_range": (800000, 1400000),  "tier": "mid"},
    {"make": "Mahindra",      "model": "Scorpio N",      "variants": ["Z4", "Z6", "Z8", "Z8L"],               "fuel": ["petrol", "diesel"], "price_range": (1400000, 2400000), "tier": "mid"},
    {"make": "Kia",           "model": "Seltos",         "variants": ["HTE", "HTK", "HTK+", "HTX", "GTX+"],   "fuel": ["petrol", "diesel"], "price_range": (1100000, 2000000), "tier": "mid"},
    {"make": "Kia",           "model": "Sonet",          "variants": ["HTE", "HTK", "HTK+", "HTX+", "GTX+"],  "fuel": ["petrol", "diesel"], "price_range": (800000, 1500000),  "tier": "mid"},
    {"make": "Honda",         "model": "City",           "variants": ["V", "VX", "ZX"],                       "fuel": ["petrol"],           "price_range": (1200000, 1600000), "tier": "mid"},
    # Premium tier  (20-60 lakh)
    {"make": "Tata",          "model": "Safari",         "variants": ["Smart", "Pure", "Adventure", "Accomplished"],"fuel": ["diesel"],      "price_range": (1600000, 2700000), "tier": "premium"},
    {"make": "Mahindra",      "model": "XUV700",         "variants": ["MX", "AX3", "AX5", "AX7", "AX7L"],     "fuel": ["petrol", "diesel"], "price_range": (1400000, 2800000), "tier": "premium"},
    {"make": "Hyundai",       "model": "Tucson",         "variants": ["Platinum", "Signature"],                "fuel": ["petrol", "diesel"], "price_range": (2800000, 3500000), "tier": "premium"},
    {"make": "Toyota",        "model": "Innova Crysta",  "variants": ["GX", "VX", "ZX"],                      "fuel": ["petrol", "diesel"], "price_range": (2000000, 2800000), "tier": "premium"},
    {"make": "Toyota",        "model": "Fortuner",       "variants": ["4x2 AT", "4x4 AT", "Legender"],        "fuel": ["petrol", "diesel"], "price_range": (3300000, 5200000), "tier": "premium"},
    {"make": "MG",            "model": "Hector",         "variants": ["Style", "Super", "Smart", "Sharp"],     "fuel": ["petrol", "diesel"], "price_range": (1400000, 2200000), "tier": "premium"},
    {"make": "Jeep",          "model": "Compass",        "variants": ["Sport", "Longitude", "Limited", "Model S"],"fuel": ["petrol", "diesel"],"price_range": (2000000, 3400000),"tier": "premium"},
    {"make": "Skoda",         "model": "Kushaq",         "variants": ["Active", "Ambition", "Style", "Monte Carlo"],"fuel": ["petrol"],      "price_range": (1200000, 2000000), "tier": "premium"},
]

COLOUR_OPTIONS = [
    "Pearl White", "Midnight Black", "Starlight Silver", "Burgundy Red",
    "Royale Blue", "Copper Bronze", "Coral Grey", "Metallic Grey",
    "Magma Grey", "Cafe White", "Fiery Red", "Nexa Blue",
]

SERVICE_TYPES = [
    "routine_maintenance", "oil_change", "tyre_replacement",
    "brake_service", "engine_repair", "body_work",
    "electrical", "ac_service", "inspection", "insurance_claim",
]

SERVICE_COST_RANGE = {
    "routine_maintenance": (2000, 6000),
    "oil_change":          (1500, 4000),
    "tyre_replacement":    (3000, 18000),
    "brake_service":       (2000, 8000),
    "engine_repair":       (5000, 45000),
    "body_work":           (3000, 30000),
    "electrical":          (1000, 12000),
    "ac_service":          (1500, 8000),
    "inspection":          (500,  2000),
    "insurance_claim":     (5000, 80000),
}

EXPENSE_CATEGORIES = [
    "rent", "utilities", "salaries", "marketing",
    "insurance", "maintenance", "supplies", "logistics", "miscellaneous",
]

LEAD_SOURCES = ["walk_in", "website", "phone", "referral", "auto_expo", "social_media"]

LEAD_CONVERSION_RATES = {
    "walk_in":      0.35,
    "website":      0.12,
    "phone":        0.18,
    "referral":     0.45,
    "auto_expo":    0.08,
    "social_media": 0.06,
}

PAYMENT_METHODS = ["cash", "finance", "lease", "exchange"]
PAYMENT_WEIGHTS = [0.15, 0.55, 0.20, 0.10]

SP_DEPARTMENTS = ["new_cars", "used_cars", "service", "finance"]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
_used_emails: set[str] = set()


def _make_name() -> str:
    """Random Indian full name."""
    if random.random() < 0.5:
        first = random.choice(FIRST_NAMES_MALE)
    else:
        first = random.choice(FIRST_NAMES_FEMALE)
    last = random.choice(LAST_NAMES)
    return f"{first} {last}"


def _make_email(name: str) -> str:
    """Unique email derived from a name."""
    parts = name.lower().split()
    base = f"{parts[0]}.{parts[-1]}"
    provider = random.choice(EMAIL_PROVIDERS)
    email = f"{base}@{provider}"
    suffix = 1
    while email in _used_emails:
        email = f"{base}{suffix}@{provider}"
        suffix += 1
    _used_emails.add(email)
    return email


def _make_phone() -> str:
    """Indian mobile number: +91 followed by 10 digits starting with 6-9."""
    first = random.choice("6789")
    rest = "".join(random.choices("0123456789", k=9))
    return f"+91{first}{rest}"


def sql_str(val: str | None) -> str:
    if val is None:
        return "NULL"
    return "'" + val.replace("'", "''") + "'"


def sql_num(val: float | int) -> str:
    return str(val)


def sql_date(d: date) -> str:
    return f"'{d.isoformat()}'"


def sql_ts(dt: datetime) -> str:
    return f"'{dt.strftime('%Y-%m-%d %H:%M:%S')}'"


def random_date_in_range(start: date, end: date) -> date:
    delta = (end - start).days
    return start + timedelta(days=random.randint(0, delta))


def weighted_random_month(year: int) -> int:
    """Month with seasonal weighting:
       March (3) and October (10) get ~2x weight (FY-end rush / festive season).
    """
    weights = [1.0] * 12
    weights[2] = 2.2   # March
    weights[9] = 2.0   # October
    weights[1] = 1.3   # February (pre-March push)
    weights[10] = 1.2  # November (post-Diwali)
    return random.choices(range(1, 13), weights=weights, k=1)[0]


def random_date_seasonal(year: int) -> date:
    month = weighted_random_month(year)
    _, last = monthrange(year, month)
    day = random.randint(1, last)
    return date(year, month, day)


def generate_vin() -> str:
    chars = string.ascii_uppercase.replace("I", "").replace("O", "").replace("Q", "") + string.digits
    return "".join(random.choices(chars, k=17))


def random_timestamp_near(d: date) -> datetime:
    hour = random.randint(9, 18)
    minute = random.randint(0, 59)
    return datetime(d.year, d.month, d.day, hour, minute, random.randint(0, 59))


# ---------------------------------------------------------------------------
# Data generators
# ---------------------------------------------------------------------------
def gen_salespersons() -> list[dict]:
    rows = []
    for i in range(1, NUM_SALESPERSONS + 1):
        hire_date = random_date_in_range(date(2018, 1, 1), date(2022, 6, 30))
        dept = random.choices(
            SP_DEPARTMENTS, weights=[0.40, 0.20, 0.25, 0.15], k=1
        )[0]
        commission = round(random.uniform(1.5, 5.0), 2)
        name = _make_name()
        rows.append({
            "id": i,
            "name": name,
            "email": _make_email(name),
            "phone": _make_phone(),
            "hire_date": hire_date,
            "department": dept,
            "commission_rate": commission,
            "is_active": True if i <= 13 else False,
            "created_at": random_timestamp_near(hire_date),
        })
    return rows


def gen_customers() -> list[dict]:
    rows = []
    for i in range(1, NUM_CUSTOMERS + 1):
        city = random.choice(INDIAN_CITIES)
        state = STATES_FOR_CITY[city]
        created = random_date_in_range(DATE_START - timedelta(days=180), DATE_END)
        name = _make_name()
        rows.append({
            "id": i,
            "name": name,
            "email": _make_email(name),
            "phone": _make_phone(),
            "city": city,
            "state": state,
            "created_at": random_timestamp_near(created),
        })
    return rows


def gen_vehicles() -> list[dict]:
    rows = []
    used_vins: set[str] = set()
    for i in range(1, NUM_VEHICLES + 1):
        car = random.choice(VEHICLE_CATALOGUE)
        variant = random.choice(car["variants"])
        fuel = random.choice(car["fuel"])
        year = random.choice([2022, 2023, 2024])
        lo, hi = car["price_range"]
        cost_price = round(random.uniform(lo, hi), 2)
        margin = random.uniform(0.05, 0.12)
        price = round(cost_price * (1 + margin), 2)

        vin = generate_vin()
        while vin in used_vins:
            vin = generate_vin()
        used_vins.add(vin)

        colour = random.choice(COLOUR_OPTIONS)
        status = random.choices(
            ["sold", "available", "reserved"], weights=[0.70, 0.20, 0.10], k=1
        )[0]
        created = random_timestamp_near(
            random_date_in_range(DATE_START, DATE_END - timedelta(days=30))
        )
        rows.append({
            "id": i,
            "make": car["make"],
            "model": car["model"],
            "year": year,
            "variant": variant,
            "colour": colour,
            "fuel_type": fuel,
            "price": price,
            "cost_price": cost_price,
            "vin": vin,
            "status": status,
            "tier": car["tier"],     # metadata — not written to SQL
            "created_at": created,
        })
    return rows


def gen_sales(customers: list, vehicles: list, salespersons: list) -> list[dict]:
    """
    Sales with:
    - seasonal peaks in March & October
    - 3 customer spending clusters (budget / mid / premium)
    - 5 planted anomalies for Isolation Forest
    """
    sold_vehicles = [v for v in vehicles if v["status"] == "sold"]
    available = [v for v in vehicles if v["status"] != "sold"]
    while len(sold_vehicles) < NUM_SALES and available:
        v = available.pop()
        v["status"] = "sold"
        sold_vehicles.append(v)

    # Assign customers to spending tiers
    customer_tiers: dict[int, str] = {}
    for c in customers:
        r = random.random()
        if r < 0.60:
            customer_tiers[c["id"]] = "budget"
        elif r < 0.90:
            customer_tiers[c["id"]] = "mid"
        else:
            customer_tiers[c["id"]] = "premium"

    rows = []
    active_sps = [sp for sp in salespersons if sp["is_active"]]

    for i in range(1, NUM_SALES + 1):
        year = random.choices([2022, 2023, 2024], weights=[0.28, 0.35, 0.37], k=1)[0]
        sale_date = random_date_seasonal(year)

        customer = random.choice(customers)
        cust_tier = customer_tiers[customer["id"]]

        tier_vehicles = [v for v in sold_vehicles if v["tier"] == cust_tier]
        vehicle = random.choice(tier_vehicles) if tier_vehicles else random.choice(sold_vehicles)

        sp = random.choice(active_sps)

        discount_pct = random.uniform(0, 0.08)
        discount = round(vehicle["price"] * discount_pct, 2)
        sale_price = round(vehicle["price"] - discount, 2)

        payment = random.choices(PAYMENT_METHODS, weights=PAYMENT_WEIGHTS, k=1)[0]

        rows.append({
            "id": i,
            "customer_id": customer["id"],
            "vehicle_id": vehicle["id"],
            "salesperson_id": sp["id"],
            "sale_date": sale_date,
            "sale_price": sale_price,
            "discount": discount,
            "payment_method": payment,
            "created_at": random_timestamp_near(sale_date),
        })

    # ---- PLANT 5 ANOMALIES ----
    anomaly_indices = random.sample(range(len(rows)), 5)

    # Anomaly 1: Sale at 40% below cost price
    sale = rows[anomaly_indices[0]]
    v = next(v for v in vehicles if v["id"] == sale["vehicle_id"])
    sale["sale_price"] = round(v["cost_price"] * 0.60, 2)
    sale["discount"] = round(v["price"] - sale["sale_price"], 2)

    # Anomaly 2: Absurdly high discount (95% off)
    sale = rows[anomaly_indices[1]]
    v = next(v for v in vehicles if v["id"] == sale["vehicle_id"])
    sale["discount"] = round(v["price"] * 0.95, 2)
    sale["sale_price"] = round(v["price"] - sale["discount"], 2)

    # Anomaly 3: Premium car sold for budget price (3 lakh)
    sale = rows[anomaly_indices[2]]
    premium_v = next((v for v in vehicles if v["tier"] == "premium"), vehicles[0])
    sale["vehicle_id"] = premium_v["id"]
    sale["sale_price"] = 300000.00
    sale["discount"] = round(premium_v["price"] - 300000, 2)

    # Anomaly 4: Sale on a future date (data entry error pattern)
    sale = rows[anomaly_indices[3]]
    sale["sale_date"] = date(2024, 12, 31)
    sale["created_at"] = datetime(2025, 1, 5, 10, 30, 0)

    # Anomaly 5: Near-zero sale (gift / writeoff / error)
    sale = rows[anomaly_indices[4]]
    sale["sale_price"] = 1.00
    sale["discount"] = round(
        next(v for v in vehicles if v["id"] == sale["vehicle_id"])["price"] - 1, 2
    )

    return rows


def gen_services(vehicles: list, customers: list) -> list[dict]:
    rows = []
    for i in range(1, NUM_SERVICES + 1):
        vehicle = random.choice(vehicles)
        customer = random.choice(customers)
        svc_type = random.choices(
            SERVICE_TYPES,
            weights=[0.25, 0.15, 0.10, 0.10, 0.08, 0.07, 0.07, 0.08, 0.05, 0.05],
            k=1,
        )[0]
        lo, hi = SERVICE_COST_RANGE[svc_type]
        cost = round(random.uniform(lo, hi), 2)
        svc_date = random_date_in_range(DATE_START, DATE_END)
        status = random.choices(
            ["completed", "scheduled", "in_progress", "cancelled"],
            weights=[0.75, 0.10, 0.10, 0.05],
            k=1,
        )[0]
        rows.append({
            "id": i,
            "vehicle_id": vehicle["id"],
            "customer_id": customer["id"],
            "service_date": svc_date,
            "service_type": svc_type,
            "description": f"{svc_type.replace('_', ' ').title()} for {vehicle['make']} {vehicle['model']}",
            "cost": cost,
            "status": status,
            "created_at": random_timestamp_near(svc_date),
        })

    # Plant 2 service anomalies: absurdly expensive routine maintenance
    for idx in random.sample(range(len(rows)), 2):
        rows[idx]["service_type"] = "routine_maintenance"
        rows[idx]["cost"] = round(random.uniform(150000, 250000), 2)
        rows[idx]["description"] = "Routine Maintenance — FLAGGED"

    return rows


def gen_inventory_log(vehicles: list) -> list[dict]:
    rows = []
    for i in range(1, NUM_INVENTORY_LOGS + 1):
        vehicle = random.choice(vehicles)
        action = random.choices(
            ["inbound", "sold", "transferred", "reserved", "returned"],
            weights=[0.35, 0.35, 0.15, 0.10, 0.05],
            k=1,
        )[0]
        logged = random_timestamp_near(
            random_date_in_range(DATE_START, DATE_END)
        )
        rows.append({
            "id": i,
            "vehicle_id": vehicle["id"],
            "action": action,
            "notes": None,
            "logged_at": logged,
            "created_at": logged,
        })
    return rows


def gen_leads(customers: list, vehicles: list, salespersons: list) -> list[dict]:
    """Leads with source-dependent conversion rates."""
    active_sps = [sp for sp in salespersons if sp["is_active"]]
    rows = []
    for i in range(1, NUM_LEADS + 1):
        source = random.choice(LEAD_SOURCES)
        conv_rate = LEAD_CONVERSION_RATES[source]

        r = random.random()
        if r < conv_rate:
            status = "converted"
        elif r < conv_rate + 0.15:
            status = "negotiation"
        elif r < conv_rate + 0.30:
            status = "qualified"
        elif r < conv_rate + 0.50:
            status = "contacted"
        elif r < conv_rate + 0.65:
            status = "lost"
        else:
            status = "new"

        created = random_date_in_range(DATE_START, DATE_END)
        customer = random.choice(customers)
        vehicle = random.choice(vehicles) if random.random() > 0.3 else None
        sp = random.choice(active_sps) if status != "new" else None

        rows.append({
            "id": i,
            "customer_id": customer["id"],
            "vehicle_id": vehicle["id"] if vehicle else None,
            "salesperson_id": sp["id"] if sp else None,
            "source": source,
            "status": status,
            "notes": None,
            "created_at": random_timestamp_near(created),
        })
    return rows


def gen_expenses() -> list[dict]:
    rows = []
    i = 1

    # Recurring monthly expenses (rent + utilities for 36 months)
    for year in [2022, 2023, 2024]:
        for month in range(1, 13):
            exp_date = date(year, month, random.randint(1, 5))
            rows.append({
                "id": i, "category": "rent",
                "amount": round(random.uniform(180000, 220000), 2),
                "description": f"Showroom rent — {exp_date.strftime('%B %Y')}",
                "expense_date": exp_date,
                "created_at": random_timestamp_near(exp_date),
            })
            i += 1
            rows.append({
                "id": i, "category": "utilities",
                "amount": round(random.uniform(25000, 55000), 2),
                "description": f"Electricity + water — {exp_date.strftime('%B %Y')}",
                "expense_date": exp_date,
                "created_at": random_timestamp_near(exp_date),
            })
            i += 1

    # Fill remaining with random one-off expenses
    amount_ranges = {
        "marketing":     (20000, 300000),
        "insurance":     (50000, 200000),
        "maintenance":   (5000, 80000),
        "supplies":      (2000, 30000),
        "logistics":     (10000, 100000),
        "miscellaneous": (1000, 50000),
        "salaries":      (400000, 900000),
        "rent":          (180000, 220000),
        "utilities":     (25000, 55000),
    }
    while i <= NUM_EXPENSES:
        cat = random.choice(EXPENSE_CATEGORIES)
        lo, hi = amount_ranges.get(cat, (5000, 50000))
        exp_date = random_date_in_range(DATE_START, DATE_END)
        rows.append({
            "id": i, "category": cat,
            "amount": round(random.uniform(lo, hi), 2),
            "description": f"{cat.replace('_', ' ').title()} expense",
            "expense_date": exp_date,
            "created_at": random_timestamp_near(exp_date),
        })
        i += 1

    return rows[:NUM_EXPENSES]


# ---------------------------------------------------------------------------
# SQL writer
# ---------------------------------------------------------------------------
def write_insert(f, table: str, columns: list[str], rows: list[dict]):
    """Write INSERT statements batched 50 rows per VALUES clause."""
    if not rows:
        return

    f.write(f"\n-- ===== {table} ({len(rows)} rows) =====\n")

    batch_size = 50
    for batch_start in range(0, len(rows), batch_size):
        batch = rows[batch_start : batch_start + batch_size]
        f.write(f"INSERT INTO {table} ({', '.join(columns)}) VALUES\n")

        value_lines = []
        for row in batch:
            vals = []
            for col in columns:
                v = row.get(col)
                if v is None:
                    vals.append("NULL")
                elif isinstance(v, bool):
                    vals.append("TRUE" if v else "FALSE")
                elif isinstance(v, datetime):
                    vals.append(sql_ts(v))
                elif isinstance(v, date):
                    vals.append(sql_date(v))
                elif isinstance(v, (int, float)):
                    vals.append(sql_num(v))
                else:
                    vals.append(sql_str(str(v)))
            value_lines.append(f"  ({', '.join(vals)})")

        f.write(",\n".join(value_lines))
        f.write(";\n")


def generate_sql(output_path: str):
    print("Generating AutoInsight seed data (seed=42)...")
    print(f"Date range: {DATE_START} to {DATE_END} (36 months)\n")

    salespersons = gen_salespersons()
    print(f"  salespersons:   {len(salespersons):>5}")

    customers = gen_customers()
    print(f"  customers:      {len(customers):>5}")

    vehicles = gen_vehicles()
    print(f"  vehicles:       {len(vehicles):>5}")

    sales = gen_sales(customers, vehicles, salespersons)
    print(f"  sales:          {len(sales):>5}")

    services = gen_services(vehicles, customers)
    print(f"  services:       {len(services):>5}")

    inventory_log = gen_inventory_log(vehicles)
    print(f"  inventory_log:  {len(inventory_log):>5}")

    leads = gen_leads(customers, vehicles, salespersons)
    print(f"  leads:          {len(leads):>5}")

    expenses = gen_expenses()
    print(f"  expenses:       {len(expenses):>5}")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("-- " + "=" * 60 + "\n")
        f.write("-- AutoInsight Seed Data\n")
        f.write("-- Generated by generate_seed_data.py  (deterministic, seed=42)\n")
        f.write("-- " + "=" * 60 + "\n")
        f.write("-- Run AFTER schema.sql\n")
        f.write("-- FK insertion order:\n")
        f.write("--   salespersons -> customers -> vehicles -> sales\n")
        f.write("--   -> services -> inventory_log -> leads -> expenses\n")
        f.write("--\n")
        f.write("-- Planted ML patterns:\n")
        f.write("--   * Seasonal sales peaks in March & October\n")
        f.write("--   * 3 customer spending clusters (budget/mid/premium)\n")
        f.write("--   * 5 anomalous sale transactions\n")
        f.write("--   * 2 anomalous service charges\n")
        f.write("--   * Source-dependent lead conversion funnels\n")
        f.write("-- " + "=" * 60 + "\n\n")
        f.write("BEGIN;\n")

        # Reset sequences
        f.write("\n-- Reset sequences\n")
        for table in ["salespersons", "customers", "vehicles", "sales",
                       "services", "inventory_log", "leads", "expenses"]:
            f.write(f"ALTER SEQUENCE {table}_id_seq RESTART WITH 1;\n")

        # FK-safe insertion order
        write_insert(f, "salespersons", [
            "id", "name", "email", "phone", "hire_date",
            "department", "commission_rate", "is_active", "created_at",
        ], salespersons)

        write_insert(f, "customers", [
            "id", "name", "email", "phone", "city", "state", "created_at",
        ], customers)

        write_insert(f, "vehicles", [
            "id", "make", "model", "year", "variant", "colour",
            "fuel_type", "price", "cost_price", "vin", "status", "created_at",
        ], vehicles)

        write_insert(f, "sales", [
            "id", "customer_id", "vehicle_id", "salesperson_id",
            "sale_date", "sale_price", "discount", "payment_method", "created_at",
        ], sales)

        write_insert(f, "services", [
            "id", "vehicle_id", "customer_id", "service_date",
            "service_type", "description", "cost", "status", "created_at",
        ], services)

        write_insert(f, "inventory_log", [
            "id", "vehicle_id", "action", "notes", "logged_at", "created_at",
        ], inventory_log)

        write_insert(f, "leads", [
            "id", "customer_id", "vehicle_id", "salesperson_id",
            "source", "status", "notes", "created_at",
        ], leads)

        write_insert(f, "expenses", [
            "id", "category", "amount", "description",
            "expense_date", "created_at",
        ], expenses)

        # Advance sequences past inserted IDs
        f.write("\n-- Advance sequences past inserted IDs\n")
        f.write(f"SELECT setval('salespersons_id_seq',  {NUM_SALESPERSONS});\n")
        f.write(f"SELECT setval('customers_id_seq',     {NUM_CUSTOMERS});\n")
        f.write(f"SELECT setval('vehicles_id_seq',      {NUM_VEHICLES});\n")
        f.write(f"SELECT setval('sales_id_seq',         {NUM_SALES});\n")
        f.write(f"SELECT setval('services_id_seq',      {NUM_SERVICES});\n")
        f.write(f"SELECT setval('inventory_log_id_seq', {NUM_INVENTORY_LOGS});\n")
        f.write(f"SELECT setval('leads_id_seq',         {NUM_LEADS});\n")
        f.write(f"SELECT setval('expenses_id_seq',      {NUM_EXPENSES});\n")

        f.write("\nCOMMIT;\n")

    size_kb = os.path.getsize(output_path) / 1024
    print(f"\nDone! Wrote {output_path} ({size_kb:.0f} KB)")
    print("\nPlanted patterns for ML detection:")
    print("  * Seasonal sales peaks in March & October  (SARIMA / Prophet)")
    print("  * 3 customer spending clusters              (K-Means)")
    print("  * 5 anomalous sale transactions             (Isolation Forest)")
    print("  * 2 anomalous service charges               (Isolation Forest)")
    print("  * Source-dependent lead conversion rates     (analytics queries)")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Generate AutoInsight seed data")
    parser.add_argument(
        "-o", "--output-dir",
        default=".",
        help="Directory to write seed.sql into (default: current dir)",
    )
    args = parser.parse_args()

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    generate_sql(str(out_dir / "seed.sql"))


if __name__ == "__main__":
    main()
