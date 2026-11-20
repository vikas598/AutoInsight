#!/usr/bin/env python3
"""
AutoInsight demo database — Indian markets: synthetic seed generator
=====================================================================
SYNTHETIC data for education and demos — not real prices, not advice.
14 fictional NSE-style companies across real Indian sectors, a synthetic
equal-weight index (AIX50), gold (₹ per 10 g) and silver (₹ per kg) on
MCX, plus 600 investors and their trades. Jan 2022 – Dec 2024 trading
days. Standard library only; deterministic.

Prices follow a one-factor model: each day a shared market move (scaled
by the stock's beta) plus the stock's own noise, with per-stock drift and
volatility. Planted patterns:

  1. Risk groups      defensive (FMCG, pharma, power: ~15–18% volatility),
                      core (banks, auto, IT, energy: ~22–27%) and volatile
                      (small-cap tech, renewables, metals: ~40–52%).
  2. Market crash     a ~16% fall in March 2023, recovered by mid-year.
                      Gold rises during the crash and is mildly negatively
                      correlated with equities overall.
  3. Volume pattern   turnover peaks around March (financial-year end) and
                      Oct–Nov (festive), dips in August, grows ~15%/year,
                      and doubles during the crash.
  4. Investor groups  casual investors (60%), active traders (30%) and
                      high-net-worth investors (10%) — different trade
                      counts and ticket sizes.
  5. Anomalies        price data: a bad tick (+38% then back), a frozen
                      zero-volume day; real-looking events: a 15x block-deal
                      volume spike, a +19% gap-up. Trades: a 50,000-share
                      fat-finger order, a trade at 10x the market price,
                      brokerage of 80% of trade value, a trade on a market
                      holiday, and three ₹40 L trades by a conservative
                      investor in a volatile stock within two days.

Usage (from the project root):
    python database/markets/generate_seed_data.py       # writes database/markets/seed.sql
"""

from __future__ import annotations

import argparse
import math
import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _seedlib import People, money, timestamp_on, write_seed_sql  # noqa: E402

SEED = 42
DATE_START = date(2022, 1, 3)
DATE_END = date(2024, 12, 31)
NUM_INVESTORS = 600
TRADING_DAYS_PER_YEAR = 252
MARKET_VOL = 0.14                       # annualised volatility of the shared market move

# Approximate NSE holidays (weekdays) — no trading on these dates
HOLIDAYS = {
    date(2022, 1, 26), date(2022, 3, 1), date(2022, 3, 18), date(2022, 4, 14), date(2022, 4, 15),
    date(2022, 5, 3), date(2022, 8, 9), date(2022, 8, 15), date(2022, 8, 31), date(2022, 10, 5),
    date(2022, 10, 24), date(2022, 10, 26), date(2022, 11, 8),
    date(2023, 1, 26), date(2023, 3, 7), date(2023, 3, 30), date(2023, 4, 4), date(2023, 4, 7),
    date(2023, 4, 14), date(2023, 5, 1), date(2023, 6, 29), date(2023, 8, 15), date(2023, 9, 19),
    date(2023, 10, 2), date(2023, 10, 24), date(2023, 11, 14), date(2023, 11, 27), date(2023, 12, 25),
    date(2024, 1, 26), date(2024, 3, 8), date(2024, 3, 25), date(2024, 3, 29), date(2024, 4, 11),
    date(2024, 4, 17), date(2024, 5, 1), date(2024, 6, 17), date(2024, 7, 17), date(2024, 8, 15),
    date(2024, 10, 2), date(2024, 11, 1), date(2024, 11, 15), date(2024, 12, 25),
}

# symbol, name, sector, start price, annual drift, annual volatility, beta, base daily volume, group
STOCKS = [
    ("MALFOOD",  "Malabar Foods Ltd",            "FMCG",               2400, 0.10, 0.15, 0.50, 900_000,   "defensive"),
    ("HIMCON",   "Himalaya Consumer Ltd",        "FMCG",               1850, 0.12, 0.16, 0.55, 1_100_000, "defensive"),
    ("DECPHARM", "Deccan Pharma Ltd",            "Pharmaceuticals",     980, 0.09, 0.17, 0.50, 1_400_000, "defensive"),
    ("KONPOWER", "Konark Power Ltd",             "Power & Utilities",   210, 0.11, 0.18, 0.60, 6_000_000, "defensive"),
    ("KAVBANK",  "Kaveri Bank Ltd",              "Banking",            1450, 0.14, 0.24, 1.10, 5_500_000, "core"),
    ("ARAFIN",   "Aravali Finance Ltd",          "Financial Services",  640, 0.13, 0.27, 1.20, 3_800_000, "core"),
    ("GANGAMOT", "Ganga Motors Ltd",             "Automobile",         3100, 0.15, 0.26, 1.00, 1_200_000, "core"),
    ("VINCEM",   "Vindhya Cement Ltd",           "Cement",             4800, 0.10, 0.23, 0.90, 450_000,   "core"),
    ("INDPETRO", "Indus Petrochem Ltd",          "Oil & Gas",          2350, 0.12, 0.22, 1.00, 4_200_000, "core"),
    ("SAGARIT",  "Sagar Infotech Ltd",           "Information Technology", 1520, 0.11, 0.24, 0.90, 2_600_000, "core"),
    ("SAHTEL",   "Sahyadri Telecom Ltd",         "Telecom",             720, 0.16, 0.23, 0.80, 4_800_000, "core"),
    ("NILTECH",  "Nilgiri Tech Solutions Ltd",   "Information Technology", 380, 0.22, 0.45, 1.40, 3_000_000, "volatile"),
    ("THARREN",  "Thar Renewables Ltd",          "Renewable Energy",    160, 0.35, 0.52, 1.50, 9_000_000, "volatile"),
    ("NARSTEEL", "Narmada Steel Ltd",            "Metals & Mining",     115, 0.12, 0.40, 1.40, 12_000_000, "volatile"),
]
# symbol, name, unit, start, drift, vol, beta, base volume (lots)
COMMODITIES = [
    ("GOLD",   "Gold (MCX, ₹ per 10 g)", "per 10 g", 48_000, 0.16, 0.13, -0.15, 12_000),
    ("SILVER", "Silver (MCX, ₹ per kg)", "per kg",   62_000, 0.12, 0.24,  0.10, 18_000),
]
INDEX = ("AIX50", "AutoInsight 50 Index (synthetic, equal-weight)", 17_500.0)
# Gold and silver are real assets people know, so their path is gently pulled
# towards a realistic long-run trend (start -> target by Dec 2024) instead of
# a pure random walk; daily moves and the crash reaction are unchanged.
TREND_TARGET = {"GOLD": 76_000, "SILVER": 88_000}
TREND_PULL = 0.015                      # fraction of the log-gap closed per day

CRASH = (date(2023, 3, 1), date(2023, 3, 24), -0.009)      # extra daily market drift
RECOVERY = (date(2023, 3, 27), date(2023, 6, 30), 0.0022)
GOLD_CRASH_BOOST = 0.004
VOLUME_MONTH = {3: 1.35, 8: 0.8, 10: 1.25, 11: 1.3, 12: 0.9}
VOLUME_GROWTH = 0.15

# Hidden investor groups — what segmentation should rediscover
INVESTOR_GROUPS = {
    #           share, trades,  ticket ₹ (lo, hi),        risk profile weights (cons, mod, aggr), stock-group weights
    "casual":  (0.60, (5, 15),  (10_000, 60_000),         (55, 40, 5),  {"defensive": 50, "core": 40, "volatile": 5, "gold": 5}),
    "active":  (0.30, (25, 50), (50_000, 300_000),        (5, 35, 60),  {"defensive": 10, "core": 45, "volatile": 45, "gold": 0}),
    "hni":     (0.10, (10, 25), (500_000, 4_000_000),     (30, 50, 20), {"defensive": 35, "core": 45, "volatile": 5, "gold": 15}),
}


def trading_days() -> list[date]:
    d, out = DATE_START, []
    while d <= DATE_END:
        if d.weekday() < 5 and d not in HOLIDAYS:
            out.append(d)
        d += timedelta(days=1)
    return out


def _in(d: date, window: tuple) -> bool:
    return window[0] <= d <= window[1]


def build() -> dict[str, list[dict]]:
    rng = random.Random(SEED)
    people = People(rng)
    days = trading_days()
    dt = 1 / TRADING_DAYS_PER_YEAR
    sq = math.sqrt(dt)

    # ---- instruments ----
    instruments = []
    for sym, name, sector, *_ in STOCKS:
        instruments.append({"symbol": sym, "name": name, "asset_class": "equity", "sector": sector,
                            "exchange": "NSE", "price_unit": "per share"})
    instruments.append({"symbol": INDEX[0], "name": INDEX[1], "asset_class": "index", "sector": None,
                        "exchange": "INDEX", "price_unit": "points"})
    for sym, name, unit, *_ in COMMODITIES:
        instruments.append({"symbol": sym, "name": name, "asset_class": "commodity", "sector": None,
                            "exchange": "MCX", "price_unit": unit})
    for i, ins in enumerate(instruments):
        ins.update(id=i + 1, is_active=True, created_at=timestamp_on(rng, date(2021, 12, 1)))
    inst_id = {i["symbol"]: i["id"] for i in instruments}

    # ---- shared market move per day ----
    market = []
    for d in days:
        m = rng.gauss(0, MARKET_VOL * sq)
        if _in(d, CRASH):
            m += CRASH[2]
        elif _in(d, RECOVERY):
            m += RECOVERY[2]
        market.append(m)

    def vol_mult(d: date, r: float) -> float:
        crash = 2.0 if _in(d, CRASH) else 1.0
        return (VOLUME_MONTH.get(d.month, 1.0) * (1 + VOLUME_GROWTH) ** (d.year - 2022)
                * (1 + 12 * abs(r)) * math.exp(rng.gauss(0, 0.25)) * crash)

    prices: list[dict] = []
    closes: dict[str, list[float]] = {}

    def simulate(sym, start, drift, vol, beta, base_vol, extra=None):
        idio = math.sqrt(max(vol ** 2 - (beta * MARKET_VOL) ** 2, (0.3 * vol) ** 2))
        close = float(start)
        series = []
        target = TREND_TARGET.get(sym)
        for k, d in enumerate(days):
            r = (drift - 0.5 * vol ** 2) * dt + beta * market[k] + rng.gauss(0, idio * sq)
            if extra:
                r += extra(d)
            if target:
                trend = start * (target / start) ** ((k + 1) / len(days))
                r += TREND_PULL * (math.log(trend) - math.log(close))
            prev = close
            close = max(1.0, prev * math.exp(r))
            day_sd = vol * sq
            open_ = prev * (1 + rng.gauss(0, 0.3 * day_sd))
            high = max(open_, close) * (1 + abs(rng.gauss(0, 0.5 * day_sd)))
            low = min(open_, close) * (1 - abs(rng.gauss(0, 0.5 * day_sd)))
            series.append(close)
            prices.append({"instrument_id": inst_id[sym], "trade_date": d, "open": money(open_),
                           "high": money(high), "low": money(low), "close": money(close),
                           "volume": int(base_vol * vol_mult(d, close / prev - 1))})
        closes[sym] = series

    for sym, _n, _s, start, drift, vol, beta, base_vol, _g in STOCKS:
        simulate(sym, start, drift, vol, beta, base_vol)
    for sym, _n, _u, start, drift, vol, beta, base_vol in COMMODITIES:
        boost = (lambda d: GOLD_CRASH_BOOST if _in(d, CRASH) else 0.0) if sym == "GOLD" else None
        simulate(sym, start, drift, vol, beta, base_vol, boost)

    # ---- equal-weight index from the 14 stocks ----
    starts = {s[0]: s[3] for s in STOCKS}
    prev = INDEX[2]
    for k, d in enumerate(days):
        level = INDEX[2] * sum(closes[s][k] / starts[s] for s in starts) / len(starts)
        day_sd = 0.14 * sq
        open_ = prev * (1 + rng.gauss(0, 0.2 * day_sd))
        prices.append({"instrument_id": inst_id[INDEX[0]], "trade_date": d, "open": money(open_),
                       "high": money(max(open_, level) * (1 + abs(rng.gauss(0, 0.3 * day_sd)))),
                       "low": money(min(open_, level) * (1 - abs(rng.gauss(0, 0.3 * day_sd)))),
                       "close": money(level), "volume": None})
        prev = level

    # ---- planted price anomalies ----
    anomalies: list[str] = []
    row = {(p["instrument_id"], p["trade_date"]): p for p in prices}

    def day_at(target: date) -> date:
        return next(d for d in days if d >= target)

    d1 = day_at(date(2022, 9, 14))
    p = row[(inst_id["NARSTEEL"], d1)]
    p["close"] = money(p["close"] * 1.38)
    p["high"] = max(p["high"], p["close"])
    anomalies.append(f"NARSTEEL {d1}: bad tick — close +38%, back to normal the next day")
    d2 = day_at(date(2024, 2, 20))
    p = row[(inst_id["KONPOWER"], d2)]
    p.update(open=p["close"], high=p["close"], low=p["close"], volume=0)
    anomalies.append(f"KONPOWER {d2}: frozen day — open = high = low = close, zero volume")
    d3 = day_at(date(2024, 6, 4))
    p = row[(inst_id["SAHTEL"], d3)]
    p["volume"] *= 15
    anomalies.append(f"SAHTEL {d3}: 15x volume (block deal)")
    d4 = day_at(date(2023, 11, 8))
    k4 = days.index(d4)
    jump = 1.19
    for k in range(k4, len(days)):                       # a real re-rating: the level persists
        q = row[(inst_id["DECPHARM"], days[k])]
        for f in ("open", "high", "low", "close"):
            q[f] = money(q[f] * jump)
    row[(inst_id["DECPHARM"], d4)]["volume"] *= 8
    anomalies.append(f"DECPHARM {d4}: +19% gap-up on 8x volume (drug approval)")

    # ---- dividends ----
    dividends = []
    for sym, *_rest in STOCKS:
        group = _rest[-1]
        for year in (2022, 2023, 2024):
            if group == "volatile" and rng.random() < 0.6:
                continue
            ex = day_at(date(year, rng.randint(6, 9), rng.randint(1, 28)))
            close = row[(inst_id[sym], ex)]["close"]
            dividends.append({"id": len(dividends) + 1, "instrument_id": inst_id[sym], "ex_date": ex,
                              "amount_per_share": money(close * rng.uniform(0.005, 0.02)),
                              "created_at": timestamp_on(rng, ex)})

    # ---- investors ----
    groups = (["casual"] * 360 + ["active"] * 180 + ["hni"] * 60)
    rng.shuffle(groups)
    investors = []
    for i in range(NUM_INVESTORS):
        name = people.name()
        city, state = people.city()
        cw = INVESTOR_GROUPS[groups[i]][3]
        investors.append({"id": i + 1, "name": name, "email": people.email(name), "phone": people.phone(),
                          "city": city, "state": state,
                          "risk_profile": rng.choices(["conservative", "moderate", "aggressive"], cw)[0],
                          "_group": groups[i]})

    # ---- trades (sells only from holdings) ----
    by_group: dict[str, list[str]] = {"gold": ["GOLD"]}
    for s in STOCKS:
        by_group.setdefault(s[8], []).append(s[0])
    day_w = [VOLUME_MONTH.get(d.month, 1.0) * (1 + VOLUME_GROWTH) ** (d.year - 2022) *
             (2.0 if _in(d, CRASH) else 1.0) for d in days]
    trades: list[dict] = []
    for inv in investors:
        _share, (tlo, thi), (klo, khi), _cw, gw = INVESTOR_GROUPS[inv["_group"]]
        n = rng.randint(tlo, thi)
        tdays = sorted(rng.choices(days, weights=day_w, k=n))
        holdings: dict[str, int] = {}
        last_ts = None
        for d in tdays:
            grp = rng.choices([g for g in gw if gw[g]], [gw[g] for g in gw if gw[g]])[0]
            sym = rng.choice(by_group[grp])
            bar = row[(inst_id[sym], d)]
            price = money(rng.uniform(bar["low"], bar["high"]))
            held = holdings.get(sym, 0)
            if held and rng.random() < 0.45:
                side, qty = "sell", max(1, int(held * rng.choice([0.25, 0.5, 1.0])))
            else:
                side, qty = "buy", max(1, int(rng.uniform(klo, khi) / price))
            holdings[sym] = held + qty if side == "buy" else held - qty
            value = price * qty
            brokerage = money(value * 0.001) if inv["_group"] == "hni" else money(min(20.0, value * 0.0003))
            # one investor's trades on the same day keep their order (a sell after its buy)
            ts = timestamp_on(rng, d, 9, 15)
            if last_ts and last_ts.date() == d and ts <= last_ts:
                ts = last_ts + timedelta(minutes=rng.randint(1, 20))
            last_ts = ts
            trades.append({"investor_id": inv["id"], "instrument_id": inst_id[sym], "trade_date": d,
                           "side": side, "quantity": qty, "price": price, "brokerage": brokerage,
                           "created_at": ts})
        inv["joined_on"] = max(date(2020, 1, 1), tdays[0] - timedelta(days=rng.randint(0, 90)))
        inv["created_at"] = timestamp_on(rng, inv["joined_on"])

    # ---- planted trade anomalies ----
    def plant(investor, sym, d, side, qty, price, brokerage, note):
        trades.append({"investor_id": investor["id"], "instrument_id": inst_id[sym], "trade_date": d,
                       "side": side, "quantity": qty, "price": money(price), "brokerage": money(brokerage),
                       "created_at": timestamp_on(rng, d, 9, 16), "_note": note})

    casual = [i for i in investors if i["_group"] == "casual"]
    conservative = next(i for i in investors if i["risk_profile"] == "conservative" and i["_group"] == "casual")
    d = day_at(date(2023, 7, 12))
    plant(casual[3], "MALFOOD", d, "buy", 50_000, row[(inst_id["MALFOOD"], d)]["close"], 20,
          "fat-finger order — 50,000 shares by a casual investor")
    d = day_at(date(2024, 1, 18))
    plant(casual[8], "HIMCON", d, "buy", 4, row[(inst_id["HIMCON"], d)]["close"] * 10, 20,
          "bought at 10x the day's market price")
    d = day_at(date(2022, 6, 9))
    px = row[(inst_id["KAVBANK"], d)]["close"]
    plant(casual[15], "KAVBANK", d, "buy", 40, px, px * 40 * 0.8, "brokerage is 80% of the trade value")
    plant(casual[22], "SAGARIT", date(2023, 10, 2), "buy", 25, row[(inst_id["SAGARIT"], day_at(date(2023, 10, 3)))]["close"], 20,
          "trade dated on a market holiday (2 Oct 2023)")
    for k, target in enumerate([date(2024, 9, 10), date(2024, 9, 10), date(2024, 9, 11)]):
        d = day_at(target)
        px = row[(inst_id["THARREN"], d)]["close"]
        plant(conservative, "THARREN", d, "buy", int(4_000_000 / px), px, 20,
              "one of three ₹40 L buys of a volatile stock by a conservative investor in two days")

    # ---- ids in date order ----
    prices.sort(key=lambda p: (p["trade_date"], p["instrument_id"]))
    for i, p in enumerate(prices):
        p["id"] = i + 1
    trades.sort(key=lambda t: (t["trade_date"], t["created_at"]))
    for i, t in enumerate(trades):
        t["id"] = i + 1
        if "_note" in t:
            sym = next(s for s, v in inst_id.items() if v == t["instrument_id"])
            anomalies.append(f"trade {t['id']} ({sym}, {t['trade_date']}): {t.pop('_note')}")
    for inv in investors:
        inv.pop("_group")
    return {"instruments": instruments, "daily_prices": prices, "dividends": dividends,
            "investors": investors, "trades": trades, "_anomalies": anomalies}


TABLES = [
    ("instruments", ["id", "symbol", "name", "asset_class", "sector", "exchange", "price_unit",
                     "is_active", "created_at"]),
    ("daily_prices", ["id", "instrument_id", "trade_date", "open", "high", "low", "close", "volume"]),
    ("dividends", ["id", "instrument_id", "ex_date", "amount_per_share", "created_at"]),
    ("investors", ["id", "name", "email", "phone", "city", "state", "risk_profile", "joined_on", "created_at"]),
    ("trades", ["id", "investor_id", "instrument_id", "trade_date", "side", "quantity", "price",
                "brokerage", "created_at"]),
]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("-o", "--output", default=str(Path(__file__).with_name("seed.sql")))
    out = Path(ap.parse_args().output)
    data = build()
    write_seed_sql(
        out, title="AutoInsight demo database: Indian markets — SYNTHETIC seed data (not real prices)",
        notes=["defensive / core / volatile stock risk groups",
               "~16% market crash in March 2023; gold rises during it",
               "volume peaks in March and Oct–Nov, dips in August",
               "casual / active / high-net-worth investor groups"] + data["_anomalies"],
        tables=[(t, cols, data[t]) for t, cols in TABLES],
        serial_tables=[t for t, _ in TABLES],
    )
    print(f"Wrote {out}  (" + ", ".join(f"{t}={len(data[t])}" for t, _ in TABLES) + ")")


if __name__ == "__main__":
    main()
