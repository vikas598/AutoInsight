#!/usr/bin/env python3
"""
AutoInsight demo database — Retail: synthetic seed generator
==============================================================
An Indian multi-category retailer: 11 physical stores + an online store,
Jan 2022 – Dec 2024. Standard library only; deterministic (SEED = 42).

Planted patterns (so every analysis has something real to find):

  1. Seasonality      Diwali peak (Oct ~2.2x, Nov ~1.9x), smaller sale-season
                      bumps in Jan, Jul and Aug; ~12% growth per year.
  2. Customer tiers   value (60%) / regular (30%) / premium (10%) — differ in
                      order frequency, basket size and categories bought.
  3. Channel shift    online share of orders grows 35% → 45% → 55% by year.
  4. Returns          apparel returns far more (mostly size issues) than
                      other categories.
  5. Anomalies        7 unusual orders (96% / 100% discounts, a 40-TV COD bulk
                      order, three ₹4.5 L same-day orders, a 120-item basket),
                      2 refunds far above the item's price, and one order
                      line priced at ₹1 against a ₹74,999 MRP.

Usage (from the project root):
    python database/retail/generate_seed_data.py         # writes database/retail/seed.sql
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
TARGET_ORDERS = 6000
NUM_CUSTOMERS = 1500

MONTH_WEIGHT = {1: 1.3, 2: 0.8, 3: 1.0, 4: 0.85, 5: 0.9, 6: 0.85,
                7: 1.25, 8: 1.3, 9: 1.0, 10: 2.2, 11: 1.9, 12: 1.2}
YEARLY_GROWTH = 0.12
ONLINE_SHARE = {2022: 0.35, 2023: 0.45, 2024: 0.55}

PHYSICAL_STORES = [
    ("Connaught Place Flagship", "Delhi", "Delhi", "flagship"),
    ("Bandra West", "Mumbai", "Maharashtra", "flagship"),
    ("Indiranagar", "Bengaluru", "Karnataka", "standard"),
    ("Banjara Hills", "Hyderabad", "Telangana", "standard"),
    ("T. Nagar", "Chennai", "Tamil Nadu", "standard"),
    ("Park Street", "Kolkata", "West Bengal", "standard"),
    ("Koregaon Park", "Pune", "Maharashtra", "standard"),
    ("CG Road", "Ahmedabad", "Gujarat", "standard"),
    ("MI Road", "Jaipur", "Rajasthan", "outlet"),
    ("Hazratganj", "Lucknow", "Uttar Pradesh", "outlet"),
    ("Cyber Hub", "Gurugram", "Haryana", "standard"),
]
STORE_WEIGHTS = [16, 16, 12, 10, 9, 8, 8, 7, 5, 4, 5]

# category -> (count, brands, [(item, mrp_low, mrp_high)])
CATALOGUE = {
    "electronics": (40, ["Voltix", "Lumio", "Zentra", "Sonic"], [
        ("Smartphone", 9_999, 79_999), ("43-inch Smart TV", 22_999, 45_999),
        ("55-inch 4K TV", 39_999, 95_999), ("Laptop", 34_999, 1_19_999),
        ("Wireless Earbuds", 1_499, 12_999), ("Smartwatch", 2_499, 24_999),
        ("Bluetooth Speaker", 1_299, 14_999), ("Tablet", 12_999, 54_999)]),
    "apparel": (60, ["Desi Threads", "UrbanKurta", "Monsoon Mill", "StreetLoom"], [
        ("Cotton Kurta", 599, 2_499), ("Denim Jeans", 999, 3_999), ("Saree", 1_299, 9_999),
        ("Polo T-shirt", 499, 1_799), ("Winter Jacket", 1_999, 6_999), ("Sneakers", 1_499, 5_999)]),
    "home_kitchen": (40, ["HomeNest", "Kitchenkraft", "Tulsi Home"], [
        ("Pressure Cooker", 1_299, 4_999), ("Mixer Grinder", 2_499, 8_999),
        ("Bedsheet Set", 799, 3_499), ("Air Fryer", 4_999, 12_999),
        ("Dinner Set", 1_499, 6_999), ("Water Purifier", 8_999, 22_999)]),
    "beauty": (30, ["Glow Veda", "Kesar & Co", "PureLeaf"], [
        ("Face Wash", 149, 499), ("Hair Oil", 199, 699), ("Moisturiser", 299, 1_299),
        ("Perfume", 799, 2_999), ("Lipstick", 299, 1_199)]),
    "groceries": (30, ["Annapurna", "Farm Fresh", "Desi Pantry"], [
        ("Basmati Rice 5kg", 499, 1_199), ("Cold-pressed Oil 1L", 199, 499),
        ("Dry Fruits Box", 599, 1_499), ("Tea 1kg", 349, 899), ("Spice Kit", 149, 599)]),
    "sports": (20, ["Khelo", "FitGear"], [
        ("Cricket Bat", 1_499, 14_999), ("Yoga Mat", 499, 1_999),
        ("Badminton Racket", 799, 4_999), ("Treadmill", 24_999, 59_999)]),
    "toys": (20, ["Chhota Champ", "PlayPal"], [
        ("Building Blocks", 499, 2_999), ("Remote-control Car", 999, 4_999),
        ("Board Game", 399, 1_999), ("Soft Toy", 299, 1_499)]),
}

# Category preference by (hidden) customer tier
TIER_CATEGORY_WEIGHTS = {
    "value":   {"groceries": 30, "beauty": 20, "apparel": 25, "toys": 10, "home_kitchen": 10, "sports": 4, "electronics": 1},
    "regular": {"groceries": 10, "beauty": 10, "apparel": 20, "toys": 5, "home_kitchen": 25, "sports": 10, "electronics": 20},
    "premium": {"groceries": 5, "beauty": 10, "apparel": 15, "toys": 5, "home_kitchen": 20, "sports": 10, "electronics": 35},
}
TIER_ORDERS = {"value": (1, 3), "regular": (4, 8), "premium": (6, 12)}
TIER_LINES = {"value": (1, 2), "regular": (1, 3), "premium": (1, 4)}
TIER_LOYALTY = {"value": (["none", "silver"], [80, 20]),
                "regular": (["silver", "gold", "none"], [55, 30, 15]),
                "premium": (["gold", "platinum"], [40, 60])}

PAY_ONLINE = (["upi", "card", "cod", "wallet", "emi"], [40, 25, 15, 10, 10])
PAY_STORE = (["upi", "cash", "card", "emi"], [40, 30, 25, 5])


def _renumber_note(note: str, new_id: dict[int, int]) -> str:
    """'order 6161: ...' -> 'order 4012: ...' after orders are renumbered by date."""
    head, rest = note.split(":", 1)
    return f"order {new_id[int(head.split()[1])]}:{rest}"


def build() -> dict[str, list[dict]]:
    rng = random.Random(SEED)
    people = People(rng)

    # ---- stores ----
    stores = [
        {"id": i + 1, "name": n, "city": c, "state": s, "store_type": t,
         "opened_on": date(rng.randint(2012, 2020), rng.randint(1, 12), 1)}
        for i, (n, c, s, t) in enumerate(PHYSICAL_STORES)
    ]
    online_id = len(stores) + 1
    stores.append({"id": online_id, "name": "Online Store", "city": "Bengaluru",
                   "state": "Karnataka", "store_type": "online", "opened_on": date(2019, 4, 1)})
    for s in stores:
        s["created_at"] = timestamp_on(rng, s["opened_on"])

    # ---- products ----
    products: list[dict] = []
    for category, (count, brands, items) in CATALOGUE.items():
        for k in range(count):
            item, lo, hi = items[k % len(items)]
            brand = brands[(k // len(items)) % len(brands)]
            tier = k // (len(items) * len(brands))            # repeat → different variant
            mrp = round(rng.uniform(lo, hi) / 10) * 10 - 1    # prices end in 9
            pid = len(products) + 1
            products.append({
                "id": pid, "sku": f"{category[:3].upper()}-{pid:04d}",
                "name": f"{brand} {item}" + (f" (Gen {tier + 2})" if tier else ""),
                "category": category, "brand": brand, "mrp": float(mrp),
                "cost_price": money(mrp * rng.uniform(0.55, 0.8)),
                "is_active": rng.random() > 0.04,
                "created_at": timestamp_on(rng, date(2021, rng.randint(1, 12), rng.randint(1, 28))),
            })
    by_cat: dict[str, list[dict]] = {}
    for p in products:
        by_cat.setdefault(p["category"], []).append(p)
    for lst in by_cat.values():
        lst.sort(key=lambda p: p["mrp"])

    # ---- customers (tier is hidden — it is what clustering should rediscover) ----
    tiers = ["value"] * 900 + ["regular"] * 450 + ["premium"] * 150
    rng.shuffle(tiers)
    customers = []
    for i in range(NUM_CUSTOMERS):
        name = people.name()
        city, state = people.city()
        loyalty_vals, loyalty_w = TIER_LOYALTY[tiers[i]]
        customers.append({"id": i + 1, "name": name, "email": people.email(name),
                          "phone": people.phone(), "city": city, "state": state,
                          "loyalty_tier": rng.choices(loyalty_vals, loyalty_w)[0],
                          "_tier": tiers[i]})

    # ---- order skeletons: count per customer by tier, then seasonal dates ----
    counts = [rng.randint(*TIER_ORDERS[c["_tier"]]) for c in customers]
    scale = TARGET_ORDERS / sum(counts)
    counts = [max(1, round(n * scale)) for n in counts]
    owners = [c for c, n in zip(customers, counts) for _ in range(n)]
    rng.shuffle(owners)
    days = [DATE_START + timedelta(d) for d in range((DATE_END - DATE_START).days + 1)]
    weights = [MONTH_WEIGHT[d.month] * (1 + YEARLY_GROWTH) ** (d.year - DATE_START.year) for d in days]
    dates = rng.choices(days, weights=weights, k=len(owners))
    skeleton = sorted(zip(dates, (c["id"] for c in owners)), key=lambda x: x[0])

    cust_by_id = {c["id"]: c for c in customers}
    orders: list[dict] = []
    items: list[dict] = []
    for d, cid in skeleton:
        cust = cust_by_id[cid]
        tier = cust["_tier"]
        oid = len(orders) + 1
        online = rng.random() < ONLINE_SHARE[d.year]
        store_id = online_id if online else rng.choices(range(1, online_id), STORE_WEIGHTS)[0]
        pay_vals, pay_w = PAY_ONLINE if online else PAY_STORE

        lines = []
        cats = TIER_CATEGORY_WEIGHTS[tier]
        for _ in range(rng.randint(*TIER_LINES[tier])):
            cat = rng.choices(list(cats), list(cats.values()))[0]
            pool = by_cat[cat]
            half = len(pool) // 2
            # premium buyers pick from the upper price half, value buyers the lower
            band = pool[half:] if tier == "premium" else pool[:half + 1] if tier == "value" else pool
            prod = rng.choice(band)
            qty = rng.randint(1, 4) if cat == "groceries" else (2 if rng.random() < 0.1 else 1)
            lines.append((prod, qty))

        gross = sum(p["mrp"] * q for p, q in lines)
        festive = d.month in (10, 11)
        disc_pct = rng.uniform(0.05, 0.25) if festive else rng.uniform(0, 0.15)
        if rng.random() < 0.35:
            disc_pct = 0.0
        discount = money(gross * disc_pct)

        age = (DATE_END - d).days
        status = ("placed" if age < 3 else "shipped" if age < 8 else
                  "cancelled" if rng.random() < 0.04 else "delivered")
        orders.append({
            "id": oid, "customer_id": cid, "store_id": store_id, "order_date": d,
            "channel": "online" if online else "in_store",
            "payment_method": rng.choices(pay_vals, pay_w)[0], "status": status,
            "items_count": sum(q for _, q in lines), "gross_amount": money(gross),
            "discount_amount": discount, "total_amount": money(gross - discount),
            "created_at": timestamp_on(rng, d),
        })
        for p, q in lines:
            items.append({"id": len(items) + 1, "order_id": oid, "product_id": p["id"],
                          "quantity": q, "unit_price": p["mrp"], "line_total": money(p["mrp"] * q),
                          "created_at": orders[-1]["created_at"]})

    # ---- planted anomalies (appended as real orders, ids continue) ----
    anomalies: list[str] = []
    prod_by_id = {p["id"]: p for p in products}
    tv = max((p for p in by_cat["electronics"] if "55-inch" in p["name"]), key=lambda p: p["mrp"])
    laptop = max((p for p in by_cat["electronics"] if "Laptop" in p["name"]), key=lambda p: p["mrp"])
    rice = by_cat["groceries"][len(by_cat["groceries"]) // 2]

    def add_order(cid, d, store_id, channel, pay, lines, discount, note, unit_prices=None):
        oid = len(orders) + 1
        gross = sum((unit_prices or {}).get(p["id"], p["mrp"]) * q for p, q in lines)
        discount = min(discount, gross)
        orders.append({"id": oid, "customer_id": cid, "store_id": store_id, "order_date": d,
                       "channel": channel, "payment_method": pay, "status": "delivered",
                       "items_count": sum(q for _, q in lines), "gross_amount": money(gross),
                       "discount_amount": money(discount), "total_amount": money(gross - discount),
                       "created_at": timestamp_on(rng, d)})
        for p, q in lines:
            up = (unit_prices or {}).get(p["id"], p["mrp"])
            items.append({"id": len(items) + 1, "order_id": oid, "product_id": p["id"], "quantity": q,
                          "unit_price": up, "line_total": money(up * q),
                          "created_at": orders[-1]["created_at"]})
        anomalies.append(f"order {oid}: {note}")
        return oid

    value_cust = next(c for c in customers if c["_tier"] == "value")
    add_order(value_cust["id"], date(2023, 6, 14), 3, "in_store", "card", [(laptop, 1)],
              laptop["mrp"] * 0.96, "96% discount on a laptop")
    new_cust = customers[-1]
    add_order(new_cust["id"], date(2024, 2, 9), online_id, "online", "cod", [(tv, 40)], 0,
              "40 x 55-inch TVs on one cash-on-delivery order")
    add_order(customers[10]["id"], date(2022, 11, 2), 2, "in_store", "upi", [(laptop, 1)],
              laptop["mrp"], "100% discount (laptop given away free)")
    for _ in range(3):
        add_order(customers[20]["id"], date(2024, 8, 21), online_id, "online", "card",
                  [(laptop, 3), (tv, 1)], 0, "one of three ~₹4.5 L orders by one customer on one day")
    add_order(customers[30]["id"], date(2023, 3, 30), 9, "in_store", "cash", [(rice, 120)], 0,
              "120-item grocery basket")
    glitch_oid = add_order(customers[40]["id"], date(2024, 10, 28), online_id, "online", "upi",
                           [(laptop, 1)], 0, f"laptop line priced at ₹1 (MRP ₹{laptop['mrp']:,.0f})",
                           unit_prices={laptop["id"]: 1.0})

    # ---- renumber orders by date, so planted ones don't stand out by id ----
    orders.sort(key=lambda o: (o["order_date"], o["created_at"]))
    new_id = {o["id"]: i + 1 for i, o in enumerate(orders)}
    for o in orders:
        o["id"] = new_id[o["id"]]
    for it in items:
        it["order_id"] = new_id[it["order_id"]]
    items.sort(key=lambda i: (i["order_id"], i["id"]))
    for i, it in enumerate(items):
        it["id"] = i + 1
    glitch_oid = new_id[glitch_oid]
    anomalies = [_renumber_note(n, new_id) for n in anomalies]

    # ---- signup date: shortly before each customer's first order (planted ones included) ----
    first_order: dict[int, date] = {}
    for o in orders:                                  # orders are in date order here
        first_order.setdefault(o["customer_id"], o["order_date"])
    for c in customers:
        fo = first_order.get(c["id"], DATE_END)
        c["signup_date"] = max(date(2021, 1, 1), fo - timedelta(days=rng.randint(0, 120)))
        c["created_at"] = timestamp_on(rng, c["signup_date"])


    # ---- returns ----
    returns: list[dict] = []
    order_by_id = {o["id"]: o for o in orders}
    RETURN_RATE = {"apparel": 0.12, "electronics": 0.04}
    APPAREL_REASONS = (["size_issue", "not_as_described", "changed_mind", "damaged"], [60, 15, 15, 10])
    OTHER_REASONS = (["damaged", "not_as_described", "wrong_item", "changed_mind"], [40, 25, 15, 20])
    for it in items:
        o = order_by_id[it["order_id"]]
        if o["status"] != "delivered" or o["id"] == glitch_oid:
            continue
        cat = prod_by_id[it["product_id"]]["category"]
        if rng.random() >= RETURN_RATE.get(cat, 0.02):
            continue
        rd = o["order_date"] + timedelta(days=rng.randint(3, 20))
        if rd > DATE_END:
            continue
        reasons, w = APPAREL_REASONS if cat == "apparel" else OTHER_REASONS
        status = rng.choices(["refunded", "approved", "rejected", "requested"], [75, 8, 10, 7])[0]
        returns.append({"id": len(returns) + 1, "order_id": o["id"], "product_id": it["product_id"],
                        "return_date": rd, "reason": rng.choices(reasons, w)[0],
                        "refund_amount": it["line_total"] if status != "rejected" else 0.0,
                        "status": status, "created_at": timestamp_on(rng, rd)})
        if status in ("refunded", "approved"):
            o["status"] = "returned"
    # two refunds far above the item's value (on expensive items, so they stand out)
    line_of = {(i["order_id"], i["product_id"]): i for i in items}
    pricey = [r for r in returns if line_of[(r["order_id"], r["product_id"])]["line_total"] > 20_000
              and r["status"] == "refunded"]
    for r in pricey[5:7]:
        line = line_of[(r["order_id"], r["product_id"])]
        r["refund_amount"] = money(line["line_total"] * 10)
        r["status"] = "refunded"
        anomalies.append(f"return {r['id']}: refund ₹{r['refund_amount']:,.0f} is 10x the item's price")

    # ---- inventory (physical stores only) ----
    inventory = []
    for s in stores[:-1]:
        for p in products:
            qty = 0 if rng.random() < 0.03 else rng.randint(0, 60)
            inventory.append({"id": len(inventory) + 1, "store_id": s["id"], "product_id": p["id"],
                              "quantity_on_hand": qty, "reorder_level": rng.randint(5, 15),
                              "last_restocked_on": DATE_END - timedelta(days=rng.randint(0, 90))})

    for c in customers:
        c.pop("_tier")
    return {"stores": stores, "customers": customers, "products": products,
            "inventory": inventory, "orders": orders, "order_items": items,
            "returns": returns, "_anomalies": anomalies}


TABLES = [
    ("stores", ["id", "name", "city", "state", "store_type", "opened_on", "created_at"]),
    ("customers", ["id", "name", "email", "phone", "city", "state", "signup_date", "loyalty_tier", "created_at"]),
    ("products", ["id", "sku", "name", "category", "brand", "mrp", "cost_price", "is_active", "created_at"]),
    ("inventory", ["id", "store_id", "product_id", "quantity_on_hand", "reorder_level", "last_restocked_on"]),
    ("orders", ["id", "customer_id", "store_id", "order_date", "channel", "payment_method", "status",
                "items_count", "gross_amount", "discount_amount", "total_amount", "created_at"]),
    ("order_items", ["id", "order_id", "product_id", "quantity", "unit_price", "line_total", "created_at"]),
    ("returns", ["id", "order_id", "product_id", "return_date", "reason", "refund_amount", "status", "created_at"]),
]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("-o", "--output", default=str(Path(__file__).with_name("seed.sql")))
    out = Path(ap.parse_args().output)
    data = build()
    write_seed_sql(
        out, title="AutoInsight demo database: Retail — seed data",
        notes=["Diwali / sale-season peaks, ~12% yearly growth",
               "value / regular / premium customer tiers",
               "online share of orders grows each year",
               "apparel has the highest return rate"] + data["_anomalies"],
        tables=[(t, cols, data[t]) for t, cols in TABLES],
        serial_tables=[t for t, _ in TABLES],
    )
    print(f"Wrote {out}  (" + ", ".join(f"{t}={len(data[t])}" for t, _ in TABLES) + ")")


if __name__ == "__main__":
    main()
