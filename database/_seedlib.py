"""
AutoInsight — shared helpers for the demo-database seed generators
===================================================================
Standard library only. Every generator creates its own random.Random(SEED)
and passes it in, so output is deterministic: the same seed.sql every run.

Used by retail/, clinic/ and markets/ generate_seed_data.py. (The original
dealership generator predates this module and is left unchanged.)
"""

from __future__ import annotations

import random
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterable

# ---------------------------------------------------------------------------
# Indian names and places
# ---------------------------------------------------------------------------
FIRST_NAMES_MALE = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Ayaan",
    "Krishna", "Ishaan", "Shaurya", "Atharva", "Advait", "Dhruv", "Kabir",
    "Rajesh", "Suresh", "Mahesh", "Vikram", "Rohan", "Amit", "Nikhil", "Rahul",
    "Sanjay", "Deepak", "Ankit", "Pradeep", "Manish", "Gaurav", "Karan",
    "Pankaj", "Sachin", "Ajay", "Vijay", "Ashish", "Harish", "Naveen", "Tarun",
    "Varun", "Kunal", "Akash", "Mohit", "Ravi", "Harsh", "Yash", "Imran",
    "Farhan", "Joseph", "Gurpreet", "Arvind",
]
FIRST_NAMES_FEMALE = [
    "Saanvi", "Aanya", "Aadhya", "Ananya", "Pari", "Anika", "Navya", "Diya",
    "Myra", "Sara", "Ira", "Kiara", "Tara", "Priya", "Neha", "Pooja", "Sneha",
    "Divya", "Anjali", "Sunita", "Kavita", "Meera", "Nisha", "Swati", "Rekha",
    "Simran", "Tanvi", "Ritu", "Pallavi", "Shweta", "Archana", "Komal",
    "Rashmi", "Vandana", "Mansi", "Isha", "Shruti", "Megha", "Garima", "Lata",
    "Geeta", "Suman", "Ritika", "Ankita", "Bhavna", "Jyoti", "Ayesha", "Mary",
    "Harleen", "Lakshmi",
]
LAST_NAMES = [
    "Sharma", "Verma", "Gupta", "Singh", "Kumar", "Patel", "Shah", "Joshi",
    "Agarwal", "Mehta", "Chopra", "Malhotra", "Kapoor", "Jain", "Reddy", "Rao",
    "Nair", "Menon", "Iyer", "Pillai", "Das", "Bose", "Chatterjee", "Banerjee",
    "Mukherjee", "Ghosh", "Sinha", "Mishra", "Tiwari", "Dubey", "Pandey",
    "Thakur", "Chauhan", "Yadav", "Khan", "Qureshi", "Fernandes", "D'Souza",
    "Gill", "Sandhu",
]
EMAIL_DOMAINS = ["gmail.com", "yahoo.co.in", "outlook.com", "rediffmail.com", "hotmail.com"]

# (city, state) — weighted towards large metros
CITIES = [
    ("Delhi", "Delhi"), ("Mumbai", "Maharashtra"), ("Bengaluru", "Karnataka"),
    ("Hyderabad", "Telangana"), ("Chennai", "Tamil Nadu"), ("Kolkata", "West Bengal"),
    ("Pune", "Maharashtra"), ("Ahmedabad", "Gujarat"), ("Jaipur", "Rajasthan"),
    ("Lucknow", "Uttar Pradesh"), ("Chandigarh", "Chandigarh"), ("Kochi", "Kerala"),
    ("Indore", "Madhya Pradesh"), ("Bhubaneswar", "Odisha"), ("Noida", "Uttar Pradesh"),
    ("Gurugram", "Haryana"), ("Nagpur", "Maharashtra"), ("Coimbatore", "Tamil Nadu"),
    ("Patna", "Bihar"), ("Guwahati", "Assam"),
]
CITY_WEIGHTS = [14, 14, 12, 9, 8, 7, 6, 5, 4, 4, 3, 3, 2, 2, 2, 2, 1, 1, 1, 1]


class People:
    """Generates unique, plausible Indian names / emails / phones."""

    def __init__(self, rng: random.Random):
        self.rng = rng
        self._emails: set[str] = set()
        self._phones: set[str] = set()

    def gender(self) -> str:
        return self.rng.choice(["male", "female"])

    def name(self, gender: str | None = None) -> str:
        g = gender or self.gender()
        first = self.rng.choice(FIRST_NAMES_MALE if g == "male" else FIRST_NAMES_FEMALE)
        return f"{first} {self.rng.choice(LAST_NAMES)}"

    def email(self, name: str, domain: str | None = None) -> str:
        base = "".join(ch for ch in name.lower().replace(" ", ".") if ch.isalnum() or ch == ".")
        while True:
            suffix = "" if self.rng.random() < 0.3 else str(self.rng.randint(1, 999))
            addr = f"{base}{suffix}@{domain or self.rng.choice(EMAIL_DOMAINS)}"
            if addr not in self._emails:
                self._emails.add(addr)
                return addr

    def phone(self) -> str:
        while True:
            p = f"+91{self.rng.choice('6789')}{self.rng.randint(0, 999_999_999):09d}"
            if p not in self._phones:
                self._phones.add(p)
                return p

    def city(self) -> tuple[str, str]:
        return self.rng.choices(CITIES, weights=CITY_WEIGHTS, k=1)[0]


# ---------------------------------------------------------------------------
# Dates
# ---------------------------------------------------------------------------
def daterange(start: date, end: date) -> Iterable[date]:
    d = start
    while d <= end:
        yield d
        d += timedelta(days=1)


def random_date(rng: random.Random, start: date, end: date) -> date:
    return start + timedelta(days=rng.randint(0, (end - start).days))


def seasonal_date(rng: random.Random, start: date, end: date, month_weight: dict[int, float],
                  growth_per_year: float = 0.0) -> date:
    """
    A date in [start, end] whose month follows `month_weight` (missing months
    weigh 1.0), with an optional year-on-year growth multiplier.
    """
    days = list(daterange(start, end))
    weights = [
        month_weight.get(d.month, 1.0) * (1 + growth_per_year) ** (d.year - start.year)
        for d in days
    ]
    return rng.choices(days, weights=weights, k=1)[0]


def seasonal_dates(rng: random.Random, n: int, start: date, end: date,
                   month_weight: dict[int, float], growth_per_year: float = 0.0) -> list[date]:
    """n seasonal dates, sorted (one weighted draw, much faster than n calls)."""
    days = list(daterange(start, end))
    weights = [
        month_weight.get(d.month, 1.0) * (1 + growth_per_year) ** (d.year - start.year)
        for d in days
    ]
    return sorted(rng.choices(days, weights=weights, k=n))


def timestamp_on(rng: random.Random, d: date, start_hour: int = 9, end_hour: int = 20) -> datetime:
    return datetime(d.year, d.month, d.day, rng.randint(start_hour, end_hour - 1),
                    rng.randint(0, 59), rng.randint(0, 59))


# ---------------------------------------------------------------------------
# SQL output
# ---------------------------------------------------------------------------
def sql_literal(v: Any) -> str:
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, (int, float)):
        return repr(round(v, 2)) if isinstance(v, float) else str(v)
    if isinstance(v, datetime):
        return f"'{v.strftime('%Y-%m-%d %H:%M:%S')}'"
    if isinstance(v, date):
        return f"'{v.isoformat()}'"
    return "'" + str(v).replace("'", "''") + "'"


def write_seed_sql(path: Path, *, title: str, notes: list[str],
                   tables: list[tuple[str, list[str], list[dict]]],
                   serial_tables: list[str], batch: int = 1000) -> None:
    """
    Write a seed.sql: one transaction, tables in the given (FK-safe) order,
    multi-row INSERTs in batches, then sequences advanced past inserted ids.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write("-- " + "=" * 60 + "\n")
        f.write(f"-- {title}\n")
        f.write("-- Generated by generate_seed_data.py (deterministic). Do not edit by hand.\n")
        f.write("-- Run AFTER schema.sql.\n")
        for n in notes:
            f.write(f"--   * {n}\n")
        f.write("-- " + "=" * 60 + "\n\nBEGIN;\n\n")
        for table, columns, rows in tables:
            f.write(f"-- ===== {table} ({len(rows)} rows) =====\n")
            for i in range(0, len(rows), batch):
                chunk = rows[i:i + batch]
                f.write(f"INSERT INTO {table} ({', '.join(columns)}) VALUES\n")
                f.write(",\n".join(
                    "  (" + ", ".join(sql_literal(r[c]) for c in columns) + ")" for r in chunk
                ))
                f.write(";\n")
            f.write("\n")
        f.write("-- Advance sequences past inserted ids\n")
        for t in serial_tables:
            f.write(f"SELECT setval(pg_get_serial_sequence('{t}', 'id'), "
                    f"COALESCE((SELECT MAX(id) FROM {t}), 1));\n")
        f.write("\nCOMMIT;\n")


def money(v: float) -> float:
    return round(v, 2)
