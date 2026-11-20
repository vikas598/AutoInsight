#!/usr/bin/env python3
"""
AutoInsight demo database — Clinic: synthetic seed generator
==============================================================
A multi-specialty hospital ("Sanjeevani Hospitals", fictional) with 10
departments, Jan 2022 – Dec 2024. Standard library only; deterministic.

Planted patterns:

  1. Seasonality      monsoon fever season (Jul–Sep ~1.8–2x) in General
                      Medicine & Paediatrics; winter pollution peak
                      (Nov–Jan) in Pulmonology; ~8% growth per year.
  2. Patient groups   occasional visitors (65%), chronic-care patients (25%,
                      frequent follow-ups, older) and surgical patients (10%,
                      few visits but high bills).
  3. Channels         teleconsult share grows each year; teleconsults have
                      far fewer no-shows.
  4. Insurance        insured patients' surgeries are mostly covered;
                      out-patient visits mostly are not.
  5. Anomalies        8 suspicious invoices: consultation-only visits billed
                      ₹2.4 L, discount AND insurance both covering one bill,
                      a 100%-discount surgery, one patient billed three
                      surgeries in six days, and a teleconsult charged for an MRI.

Usage (from the project root):
    python database/clinic/generate_seed_data.py        # writes database/clinic/seed.sql
"""

from __future__ import annotations

import argparse
import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _seedlib import People, money, timestamp_on, write_seed_sql  # noqa: E402

SEED = 42
DATE_START = date(2022, 1, 1)
DATE_END = date(2024, 12, 31)
NUM_PATIENTS = 2500
YEARLY_GROWTH = 0.08
TELECONSULT_SHARE = {2022: 0.06, 2023: 0.12, 2024: 0.18}

MONSOON = {7: 1.8, 8: 2.0, 9: 1.7, 12: 1.1, 1: 1.1}
WINTER = {11: 1.6, 12: 1.8, 1: 1.6, 2: 1.2}

# name -> (category, n_doctors, (fee_lo, fee_hi), month_weight, diagnoses, extras, surgeries)
#   extras:    (category, name, cost_lo, cost_hi, probability)
#   surgeries: (name, cost_lo, cost_hi)
DEPARTMENTS = {
    "General Medicine": ("clinical", 7, (500, 800), MONSOON,
        ["Viral fever", "Dengue fever", "Typhoid", "Hypertension", "Type 2 diabetes", "Gastroenteritis"],
        [("lab_test", "Complete blood count", 350, 600, 0.5), ("lab_test", "Dengue NS1 antigen", 800, 1200, 0.15),
         ("medication", "Prescribed medicines", 200, 2500, 0.8)], []),
    "Paediatrics": ("clinical", 4, (600, 900), {7: 1.7, 8: 1.9, 9: 1.6},
        ["Viral fever", "Common cold", "Vaccination", "Gastroenteritis"],
        [("lab_test", "Complete blood count", 350, 600, 0.3), ("procedure", "Vaccination", 800, 2500, 0.25),
         ("medication", "Prescribed medicines", 150, 1200, 0.7)], []),
    "Cardiology": ("clinical", 4, (1000, 1500), {12: 1.15, 1: 1.15},
        ["Hypertension", "Coronary artery disease", "Arrhythmia", "Chest pain evaluation"],
        [("imaging", "ECG", 300, 600, 0.7), ("imaging", "Echocardiogram", 2000, 3500, 0.3),
         ("lab_test", "Lipid profile", 600, 1000, 0.5), ("medication", "Prescribed medicines", 500, 3000, 0.8)],
        [("Angioplasty", 150_000, 280_000)]),
    "Orthopaedics": ("surgical", 4, (800, 1200), {},
        ["Knee osteoarthritis", "Fracture", "Back pain", "Sports injury"],
        [("imaging", "X-ray", 500, 1200, 0.6), ("imaging", "MRI scan", 5000, 9000, 0.15),
         ("therapy", "Physiotherapy session", 800, 1500, 0.35), ("medication", "Prescribed medicines", 300, 1500, 0.5)],
        [("Knee replacement", 180_000, 320_000), ("ACL reconstruction", 90_000, 160_000)]),
    "Gynaecology": ("clinical", 4, (800, 1200), {},
        ["Antenatal check-up", "PCOS", "Routine check-up"],
        [("imaging", "Ultrasound", 1200, 2500, 0.5), ("lab_test", "Hormone panel", 900, 2000, 0.4),
         ("medication", "Prescribed medicines", 200, 1500, 0.5)],
        [("Caesarean delivery", 60_000, 120_000)]),
    "Dermatology": ("clinical", 3, (700, 1000), {7: 1.3, 8: 1.4},
        ["Acne", "Eczema", "Fungal infection", "Hair loss"],
        [("medication", "Prescribed medicines", 300, 2000, 0.9), ("procedure", "Chemical peel", 2500, 6000, 0.1)], []),
    "ENT": ("clinical", 3, (600, 900), {12: 1.3, 1: 1.3},
        ["Sinusitis", "Ear infection", "Tonsillitis"],
        [("procedure", "Ear cleaning", 500, 1500, 0.2), ("medication", "Prescribed medicines", 200, 1200, 0.8)], []),
    "Pulmonology": ("clinical", 3, (900, 1300), WINTER,
        ["Asthma", "COPD", "Bronchitis"],
        [("imaging", "Chest X-ray", 500, 900, 0.5), ("lab_test", "Spirometry", 800, 1500, 0.4),
         ("medication", "Prescribed medicines", 300, 2500, 0.9)], []),
    "General Surgery": ("surgical", 4, (900, 1300), {},
        ["Appendicitis", "Gallstones", "Hernia", "Pre-surgery evaluation"],
        [("imaging", "Ultrasound", 1200, 2500, 0.5), ("lab_test", "Pre-operative tests", 1500, 3500, 0.6)],
        [("Laparoscopic appendectomy", 60_000, 110_000), ("Cholecystectomy", 70_000, 130_000),
         ("Hernia repair", 50_000, 90_000)]),
    "Pathology & Diagnostics": ("diagnostic", 4, (200, 400), {},
        ["Health check-up"],
        [("lab_test", "Full body check-up", 1500, 4500, 1.0)], []),
}
DEPT_NAMES = list(DEPARTMENTS)

SPECIALIZATION = {
    "General Medicine": "Internal medicine", "Paediatrics": "Paediatrician",
    "Cardiology": "Cardiologist", "Orthopaedics": "Orthopaedic surgeon",
    "Gynaecology": "Obstetrician & gynaecologist", "Dermatology": "Dermatologist",
    "ENT": "ENT surgeon", "Pulmonology": "Pulmonologist",
    "General Surgery": "General & laparoscopic surgeon", "Pathology & Diagnostics": "Pathologist",
}

# Hidden patient groups — what segmentation should rediscover
GROUP_VISITS = {"occasional": (1, 2), "chronic": (7, 14), "surgical": (2, 4)}
OCCASIONAL_DEPTS = {"General Medicine": 35, "Dermatology": 12, "ENT": 12, "Gynaecology": 8,
                    "Pulmonology": 8, "Pathology & Diagnostics": 10, "Orthopaedics": 8, "Cardiology": 4}
CHILD_DEPTS = {"Paediatrics": 70, "ENT": 15, "Dermatology": 10, "Pathology & Diagnostics": 5}
CHRONIC_DEPTS = {"Cardiology": 35, "General Medicine": 35, "Pulmonology": 15, "Pathology & Diagnostics": 15}
SURGICAL_DEPTS = {"Orthopaedics": 40, "General Surgery": 35, "Cardiology": 15, "Gynaecology": 10}

INSURERS = ["Star Health", "HDFC ERGO", "ICICI Lombard", "Niva Bupa", "Care Health", "Ayushman Bharat (PM-JAY)"]
BLOOD_GROUPS = (["O+", "B+", "A+", "AB+", "O-", "B-", "A-", "AB-"], [37, 32, 22, 6, 1, 1, 0.6, 0.4])


def _age(dob: date, on: date) -> int:
    return on.year - dob.year - ((on.month, on.day) < (dob.month, dob.day))


def build() -> dict[str, list[dict]]:
    rng = random.Random(SEED)
    people = People(rng)
    days = [DATE_START + timedelta(d) for d in range((DATE_END - DATE_START).days + 1)]

    cum_weights: dict[str, list[float]] = {}
    for dept, spec in DEPARTMENTS.items():
        total, cum = 0.0, []
        for d in days:
            total += spec[3].get(d.month, 1.0) * (1 + YEARLY_GROWTH) ** (d.year - DATE_START.year)
            cum.append(total)
        cum_weights[dept] = cum

    def dept_date(dept: str) -> date:
        return rng.choices(days, cum_weights=cum_weights[dept], k=1)[0]

    # ---- departments & doctors ----
    departments = [{"id": i + 1, "name": n, "category": DEPARTMENTS[n][0],
                    "created_at": timestamp_on(rng, date(2015, 1, 1))} for i, n in enumerate(DEPT_NAMES)]
    dept_id = {d["name"]: d["id"] for d in departments}
    doctors: list[dict] = []
    docs_by_dept: dict[str, list[dict]] = {}
    for dname, (_, n_docs, (flo, fhi), *_rest) in DEPARTMENTS.items():
        for _ in range(n_docs):
            g = people.gender()
            name = "Dr. " + people.name(g)
            doc = {"id": len(doctors) + 1, "name": name,
                   "email": people.email(name.replace("Dr. ", ""), "sanjeevani.health"),
                   "phone": people.phone(), "department_id": dept_id[dname],
                   "specialization": SPECIALIZATION[dname],
                   "consultation_fee": float(rng.randrange(flo, fhi + 1, 50)),
                   "joined_on": date(rng.randint(2010, 2021), rng.randint(1, 12), rng.randint(1, 28)),
                   "is_active": True}
            doc["created_at"] = timestamp_on(rng, doc["joined_on"])
            doctors.append(doc)
            docs_by_dept.setdefault(dname, []).append(doc)
    doctors[-5]["is_active"] = False

    # ---- patients (group is hidden) ----
    groups = ["occasional"] * 1625 + ["chronic"] * 625 + ["surgical"] * 250
    rng.shuffle(groups)
    patients = []
    for i in range(NUM_PATIENTS):
        grp = groups[i]
        gender = rng.choices(["male", "female", "other"], [49, 50, 1])[0]
        name = people.name(gender if gender != "other" else None)
        if grp == "chronic":
            age = rng.randint(45, 82)
        elif grp == "surgical":
            age = rng.randint(25, 75)
        else:
            age = rng.randint(1, 14) if rng.random() < 0.2 else rng.randint(15, 70)
        dob = date(2023 - age, rng.randint(1, 12), rng.randint(1, 28))
        city, state = people.city()
        insured_p = {"occasional": 0.30, "chronic": 0.55, "surgical": 0.60}[grp]
        patients.append({
            "id": i + 1, "name": name, "email": people.email(name) if rng.random() < 0.7 else None,
            "phone": people.phone(), "gender": gender, "date_of_birth": dob,
            "blood_group": rng.choices(*BLOOD_GROUPS)[0], "city": city, "state": state,
            "insurance_provider": rng.choice(INSURERS) if rng.random() < insured_p else None,
            "_group": grp, "_child": age < 15,
        })

    # ---- appointments ----
    appts: list[dict] = []
    for p in patients:
        grp = p["_group"]
        n = rng.randint(*GROUP_VISITS[grp])
        if p["_child"]:
            pool = CHILD_DEPTS
        elif grp == "chronic":
            pool = CHRONIC_DEPTS
        elif grp == "surgical":
            pool = SURGICAL_DEPTS
        else:
            pool = {k: v for k, v in OCCASIONAL_DEPTS.items() if k != "Gynaecology" or p["gender"] == "female"}
        main_dept = rng.choices(list(pool), list(pool.values()))[0]
        if main_dept == "Gynaecology" and p["gender"] != "female":
            main_dept = "General Surgery"
        surgery_slot = rng.randrange(n) if grp == "surgical" else -1
        for k in range(n):
            # chronic patients mostly stay with one department; others wander a little
            dept = main_dept if (grp != "occasional" or rng.random() < 0.6) else \
                rng.choices(list(pool), list(pool.values()))[0]
            if dept == "Gynaecology" and p["gender"] != "female":
                dept = main_dept if main_dept != "Gynaecology" else "General Medicine"
            appts.append({"patient": p, "dept": dept, "date": dept_date(dept), "surgery": k == surgery_slot})

    appts.sort(key=lambda a: a["date"])
    seen_patient: set[int] = set()
    appointments, treatments, invoices = [], [], []
    for a in appts:
        p, dept, d = a["patient"], a["dept"], a["date"]
        doc = rng.choice([x for x in docs_by_dept[dept] if x["is_active"]] or docs_by_dept[dept])
        if p["id"] not in seen_patient:
            visit_type = "new"
            seen_patient.add(p["id"])
        elif dept in ("General Medicine", "General Surgery", "Orthopaedics") and rng.random() < 0.05:
            visit_type = "emergency"
        elif not a["surgery"] and dept not in ("Pathology & Diagnostics",) and rng.random() < TELECONSULT_SHARE[d.year] * 2:
            visit_type = "teleconsult"
        else:
            visit_type = "follow_up"

        if a["surgery"]:
            status = "completed"
        elif (DATE_END - d).days < 10 and rng.random() < 0.6:
            status = "scheduled"
        else:
            no_show = 0.02 if visit_type == "teleconsult" else 0.09
            status = rng.choices(["completed", "cancelled", "no_show"], [1 - 0.08 - no_show, 0.08, no_show])[0]

        aid = len(appointments) + 1
        diagnoses = DEPARTMENTS[dept][4]
        appointments.append({
            "id": aid, "patient_id": p["id"], "doctor_id": doc["id"], "appointment_date": d,
            "visit_type": visit_type, "status": status,
            "diagnosis": rng.choice(diagnoses) if status == "completed" else None,
            "created_at": timestamp_on(rng, d - timedelta(days=rng.randint(0, 14))),
        })
        if status != "completed":
            continue

        # ---- treatments ----
        lines = [("consultation", "Consultation" if visit_type != "teleconsult" else "Teleconsultation",
                  money(doc["consultation_fee"] * (0.7 if visit_type == "teleconsult" else 1)))]
        for cat, name, lo, hi, prob in DEPARTMENTS[dept][5]:
            if visit_type == "teleconsult" and cat in ("imaging", "procedure", "therapy", "lab_test"):
                continue
            if rng.random() < prob:
                lines.append((cat, name, float(rng.randrange(lo, hi + 1, 50))))
        if a["surgery"]:
            sname, lo, hi = rng.choice(DEPARTMENTS[dept][6])
            lines.append(("surgery", sname, float(rng.randrange(lo, hi + 1, 500))))
        ts = timestamp_on(rng, d)
        for cat, name, cost in lines:
            treatments.append({"id": len(treatments) + 1, "appointment_id": aid, "name": name,
                               "category": cat, "cost": cost, "created_at": ts})

        # ---- invoice ----
        gross = sum(c for _, _, c in lines)
        discount = 0.0
        if _age(p["date_of_birth"], d) >= 60 and rng.random() < 0.5:
            discount = gross * 0.10                     # senior-citizen discount
        elif rng.random() < 0.08:
            discount = gross * rng.uniform(0.02, 0.05)
        insurance = 0.0
        if p["insurance_provider"]:
            if a["surgery"] or any(c in ("procedure",) for c, _, _ in lines):
                insurance = (gross - discount) * rng.uniform(0.6, 0.9)
            elif rng.random() < 0.2:
                insurance = (gross - discount) * rng.uniform(0.3, 0.5)
        net = max(0.0, gross - discount - insurance)
        inv_date = d + timedelta(days=rng.randint(1, 3) if a["surgery"] else 0)
        recent = (DATE_END - inv_date).days < 30
        pay_status = rng.choices(["paid", "pending", "partially_paid", "written_off"],
                                 [70, 20, 8, 2] if recent else [88, 5, 5, 2])[0]
        method = None if pay_status == "pending" else (
            "insurance" if net == 0 else rng.choices(["upi", "card", "cash"], [45, 30, 25])[0])
        invoices.append({"id": len(invoices) + 1, "appointment_id": aid, "patient_id": p["id"],
                         "invoice_date": min(inv_date, DATE_END), "gross_amount": money(gross),
                         "discount_amount": money(discount), "insurance_covered": money(insurance),
                         "net_amount": money(net), "payment_status": pay_status,
                         "payment_method": method, "created_at": timestamp_on(rng, min(inv_date, DATE_END))})

    # ---- registration shortly before the first visit ----
    first: dict[int, date] = {}
    for ap in appointments:
        first.setdefault(ap["patient_id"], ap["appointment_date"])
    for p in patients:
        p["registered_on"] = max(date(2020, 1, 1), first.get(p["id"], DATE_END) - timedelta(days=rng.randint(0, 30)))
        p["created_at"] = timestamp_on(rng, p["registered_on"])

    # ---- planted anomalies ----
    anomalies: list[str] = []
    inv_by_appt = {i["appointment_id"]: i for i in invoices}
    tr_by_appt: dict[int, list[dict]] = {}
    for t in treatments:
        tr_by_appt.setdefault(t["appointment_id"], []).append(t)
    consult_only = [ap for ap in appointments if ap["status"] == "completed"
                    and len(tr_by_appt.get(ap["id"], [])) == 1 and ap["visit_type"] != "teleconsult"]

    def reprice(inv, gross, discount, insurance, status="paid", method="upi"):
        inv.update(gross_amount=money(gross), discount_amount=money(discount),
                   insurance_covered=money(insurance), net_amount=money(max(0.0, gross - discount - insurance)),
                   payment_status=status, payment_method=method)

    for ap in (consult_only[len(consult_only) // 4], consult_only[3 * len(consult_only) // 4]):
        t = tr_by_appt[ap["id"]][0]
        t["cost"] = 240_000.0
        reprice(inv_by_appt[ap["id"]], 240_000, 0, 0, "paid", "card")
        anomalies.append(f"invoice {inv_by_appt[ap['id']]['id']}: consultation-only visit billed ₹2,40,000")

    surg_invoices = [inv_by_appt[aid] for aid, ts in tr_by_appt.items()
                     if any(t["category"] == "surgery" for t in ts)]
    inv = surg_invoices[len(surg_invoices) // 5]
    reprice(inv, inv["gross_amount"], inv["gross_amount"], inv["gross_amount"], "paid", "insurance")
    anomalies.append(f"invoice {inv['id']}: discount AND insurance each cover the full ₹{inv['gross_amount']:,.0f} bill")
    inv = surg_invoices[3 * len(surg_invoices) // 5]
    reprice(inv, inv["gross_amount"], inv["gross_amount"], 0, "written_off", None)
    anomalies.append(f"invoice {inv['id']}: 100% discount on a ₹{inv['gross_amount']:,.0f} surgery, written off")

    # one patient billed three surgeries in six days
    victim = next(p for p in patients if p["_group"] == "occasional" and not p["_child"] and p["id"] in first)
    ortho_doc = docs_by_dept["Orthopaedics"][0]
    for k, d in enumerate([date(2024, 5, 6), date(2024, 5, 9), date(2024, 5, 12)]):
        aid = len(appointments) + 1
        appointments.append({"id": aid, "patient_id": victim["id"], "doctor_id": ortho_doc["id"],
                             "appointment_date": d, "visit_type": "follow_up", "status": "completed",
                             "diagnosis": "Knee osteoarthritis", "created_at": timestamp_on(rng, d)})
        cost = 240_000.0 + k * 1_500
        treatments.append({"id": len(treatments) + 1, "appointment_id": aid, "name": "Knee replacement",
                           "category": "surgery", "cost": cost, "created_at": timestamp_on(rng, d)})
        invoices.append({"id": len(invoices) + 1, "appointment_id": aid, "patient_id": victim["id"],
                         "invoice_date": d, "gross_amount": cost, "discount_amount": 0.0,
                         "insurance_covered": 0.0, "net_amount": cost, "payment_status": "paid",
                         "payment_method": "card", "created_at": timestamp_on(rng, d)})
        anomalies.append(f"invoice {invoices[-1]['id']}: one of three knee replacements billed to "
                         f"patient {victim['id']} within six days")

    tele = next(ap for ap in appointments if ap["visit_type"] == "teleconsult" and ap["status"] == "completed"
                and ap["appointment_date"].year == 2024)
    treatments.append({"id": len(treatments) + 1, "appointment_id": tele["id"], "name": "MRI scan",
                       "category": "imaging", "cost": 8_000.0, "created_at": timestamp_on(rng, tele["appointment_date"])})
    inv = inv_by_appt[tele["id"]]
    reprice(inv, inv["gross_amount"] + 8_000, inv["discount_amount"], inv["insurance_covered"],
            inv["payment_status"], inv["payment_method"] or "upi")
    anomalies.append(f"invoice {inv['id']}: teleconsultation charged for an in-person MRI scan")

    # ---- renumber appointments by date (planted ones were appended) ----
    appointments.sort(key=lambda ap: (ap["appointment_date"], ap["id"]))
    new_id = {ap["id"]: i + 1 for i, ap in enumerate(appointments)}
    for ap in appointments:
        ap["id"] = new_id[ap["id"]]
    for t in treatments:
        t["appointment_id"] = new_id[t["appointment_id"]]
    for i in invoices:
        i["appointment_id"] = new_id[i["appointment_id"]]
    treatments.sort(key=lambda t: (t["appointment_id"], t["id"]))
    invoices.sort(key=lambda i: i["appointment_id"])
    inv_new = {}
    for k, t in enumerate(treatments):
        t["id"] = k + 1
    for k, i in enumerate(invoices):
        inv_new[i["id"]] = k + 1
        i["id"] = k + 1
    anomalies = [f"invoice {inv_new[int(n.split(':')[0].split()[1])]}:{n.split(':', 1)[1]}" for n in anomalies]

    for p in patients:
        p.pop("_group"), p.pop("_child")
    return {"departments": departments, "doctors": doctors, "patients": patients,
            "appointments": appointments, "treatments": treatments, "invoices": invoices,
            "_anomalies": anomalies}


TABLES = [
    ("departments", ["id", "name", "category", "created_at"]),
    ("doctors", ["id", "name", "email", "phone", "department_id", "specialization",
                 "consultation_fee", "joined_on", "is_active", "created_at"]),
    ("patients", ["id", "name", "email", "phone", "gender", "date_of_birth", "blood_group",
                  "city", "state", "insurance_provider", "registered_on", "created_at"]),
    ("appointments", ["id", "patient_id", "doctor_id", "appointment_date", "visit_type",
                      "status", "diagnosis", "created_at"]),
    ("treatments", ["id", "appointment_id", "name", "category", "cost", "created_at"]),
    ("invoices", ["id", "appointment_id", "patient_id", "invoice_date", "gross_amount", "discount_amount",
                  "insurance_covered", "net_amount", "payment_status", "payment_method", "created_at"]),
]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("-o", "--output", default=str(Path(__file__).with_name("seed.sql")))
    out = Path(ap.parse_args().output)
    data = build()
    write_seed_sql(
        out, title="AutoInsight demo database: Clinic — seed data",
        notes=["monsoon fever peak (Jul–Sep), winter respiratory peak (Nov–Jan)",
               "occasional / chronic-care / surgical patient groups",
               "teleconsult share grows each year"] + data["_anomalies"],
        tables=[(t, cols, data[t]) for t, cols in TABLES],
        serial_tables=[t for t, _ in TABLES],
    )
    print(f"Wrote {out}  (" + ", ".join(f"{t}={len(data[t])}" for t, _ in TABLES) + ")")


if __name__ == "__main__":
    main()
