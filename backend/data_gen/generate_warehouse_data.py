"""
generate_warehouse_data.py
Generates simulated warehouse order history with:
  - Pareto (80/20) demand distribution: top ~6 items = ~80% of picks
  - Three customer segments: Fleet Operator, Individual Garage, Urgent/Express
  - Time-of-day demand curves: fleet orders dominate mornings, urgent orders in evenings
  - Day-of-week patterns: weekdays busier than weekends, Monday peak
  - Item affinity groups: co-purchased items to make FP-Growth non-trivial

Run: python data_gen/generate_warehouse_data.py
"""

import pandas as pd
import numpy as np
import random
from datetime import datetime, timedelta
import os

random.seed(42)
np.random.seed(42)

# ── Product catalog (30 SKUs) ─────────────────────────────────────────────────
PRODUCTS = [
    "Engine Oil",   "Oil Filter",   "Air Filter",  "Spark Plug",   "Brake Pad",
    "Wiper Blade",  "Coolant",      "Transmission Fluid", "Battery", "Headlight Bulb",
    "Tail Light",   "Fuel Filter",  "Timing Belt", "Alternator",  "Starter Motor",
    "Radiator",     "Thermostat",   "Water Pump",  "Power Steering Fluid", "Clutch Plate",
    "Shock Absorber", "CV Joint",   "Tie Rod",     "Ball Joint",  "Brake Disc",
    "Exhaust Pipe", "Oxygen Sensor","MAF Sensor",  "Cabin Filter","TPMS Sensor",
]

# ── Pareto item weights (80/20 rule) ──────────────────────────────────────────
# Pareto distribution: shape=1.5 gives realistic skew.
# Top 6 items will account for ~80% of individual item picks.
_raw_weights = np.random.pareto(a=1.5, size=len(PRODUCTS)) + 1
ITEM_WEIGHTS = (_raw_weights / _raw_weights.sum()).tolist()

# ── Affinity groups (items frequently bought together) ────────────────────────
AFFINITY_GROUPS = [
    ["Engine Oil", "Oil Filter", "Air Filter"],           # routine service
    ["Spark Plug", "Timing Belt", "Air Filter"],          # tune-up
    ["Brake Pad", "Brake Disc"],                          # brake refresh
    ["Battery", "Alternator", "Starter Motor"],           # electrical
    ["Headlight Bulb", "Tail Light"],                     # lighting
    ["Radiator", "Coolant", "Thermostat", "Water Pump"],  # cooling system
    ["Shock Absorber", "Tie Rod", "Ball Joint"],          # suspension
    ["Oxygen Sensor", "MAF Sensor", "Fuel Filter"],       # sensors/fuel
    ["Clutch Plate", "Transmission Fluid"],               # drivetrain
    ["CV Joint", "Power Steering Fluid"],                 # steering/axle
]

# ── Customer segments ─────────────────────────────────────────────────────────
# Each segment defines: probability, order size range, and behaviour type
SEGMENTS = {
    "fleet":   {"prob": 0.35, "size": (5, 10), "affinity_bias": 0.80},
    "garage":  {"prob": 0.45, "size": (2, 5),  "affinity_bias": 0.60},
    "urgent":  {"prob": 0.20, "size": (1, 2),  "affinity_bias": 0.25},
}

# ── Time-of-day weights (hour → relative demand) ──────────────────────────────
# Fleet operators place bulk orders early morning
# Individual garages peak mid-morning to afternoon
# Urgent orders spike in late afternoon / early evening
HOUR_WEIGHTS = {
    6: 0.04,  7: 0.08,  8: 0.12,  9: 0.13,
   10: 0.11, 11: 0.09, 12: 0.06, 13: 0.07,
   14: 0.08, 15: 0.08, 16: 0.07, 17: 0.05, 18: 0.02,
}
_HOURS = list(HOUR_WEIGHTS.keys())
_HOUR_PROBS = np.array(list(HOUR_WEIGHTS.values()))
_HOUR_PROBS /= _HOUR_PROBS.sum()

# ── Day-of-week weights (0=Mon … 6=Sun) ──────────────────────────────────────
DOW_WEIGHTS = [0.22, 0.20, 0.18, 0.16, 0.14, 0.06, 0.04]  # Mon heaviest, Sun lightest


def _pick_segment() -> str:
    r = random.random()
    cumulative = 0.0
    for seg, cfg in SEGMENTS.items():
        cumulative += cfg["prob"]
        if r < cumulative:
            return seg
    return "garage"


def _pick_items_pareto(n: int, exclude: list[str]) -> list[str]:
    """Pick n items using Pareto-weighted sampling (without replacement)."""
    pool = [p for p in PRODUCTS if p not in exclude]
    weights = [ITEM_WEIGHTS[PRODUCTS.index(p)] for p in pool]
    total = sum(weights)
    norm_weights = [w / total for w in weights]
    chosen = np.random.choice(pool, size=min(n, len(pool)), replace=False, p=norm_weights)
    return list(chosen)


def generate_order(order_id: str, timestamp: datetime) -> dict:
    segment = _pick_segment()
    cfg = SEGMENTS[segment]
    size_min, size_max = cfg["size"]
    n_items = random.randint(size_min, size_max)
    affinity_bias = cfg["affinity_bias"]

    items = []

    # Affinity-group picks
    if random.random() < affinity_bias and n_items >= 2:
        group = random.choice(AFFINITY_GROUPS)
        valid = [i for i in group if i in PRODUCTS]
        # Take 2..all from affinity group
        take = random.randint(min(2, len(valid)), len(valid))
        items = random.sample(valid, take)

    # Fill remaining slots with Pareto-weighted random items
    remaining = n_items - len(items)
    if remaining > 0:
        items += _pick_items_pareto(remaining, exclude=items)

    # Deduplicate (should be clean already, safety net)
    items = list(dict.fromkeys(items))[:n_items]

    return {
        "order_id": order_id,
        "timestamp": timestamp.strftime("%Y-%m-%d %H:%M:%S"),
        "segment": segment,
        "items": "|".join(sorted(items)),
        "num_items": len(items),
    }


def _random_timestamp(start_date: datetime) -> datetime:
    """Generate a timestamp with realistic day-of-week and hour-of-day distribution."""
    # Pick a day within 365 days, weighted by day-of-week
    day_offset = random.randint(0, 364)
    candidate = start_date + timedelta(days=day_offset)
    dow = candidate.weekday()  # 0=Mon

    # Rejection sample to weight day-of-week
    while random.random() > DOW_WEIGHTS[dow] / max(DOW_WEIGHTS):
        day_offset = random.randint(0, 364)
        candidate = start_date + timedelta(days=day_offset)
        dow = candidate.weekday()

    hour = int(np.random.choice(_HOURS, p=_HOUR_PROBS))
    minute = random.randint(0, 59)
    return candidate.replace(hour=hour, minute=minute, second=0)


def main():
    start_date = datetime(2024, 1, 1)
    records = []
    for i in range(1, 2001):
        ts = _random_timestamp(start_date)
        records.append(generate_order(f"ORD-{i:04d}", ts))

    df = pd.DataFrame(records).sort_values("timestamp").reset_index(drop=True)

    os.makedirs("data", exist_ok=True)
    path = os.path.join("data", "warehouse_orders.csv")
    df.to_csv(path, index=False)

    # ── Summary stats ──────────────────────────────────────────────────────────
    print(f"✅ Generated {len(df)} warehouse orders → {path}\n")

    print("── Segment distribution ──")
    print(df["segment"].value_counts().to_string())

    print("\n── Top 10 most picked items (Pareto check) ──")
    from collections import Counter
    all_items = [item for row in df["items"] for item in row.split("|")]
    counter = Counter(all_items)
    total_picks = sum(counter.values())
    top10 = counter.most_common(10)
    cumulative = 0
    for rank, (item, count) in enumerate(top10, 1):
        cumulative += count
        pct = count / total_picks * 100
        cum_pct = cumulative / total_picks * 100
        print(f"  #{rank:2d}  {item:<25s}  {count:4d} picks  ({pct:4.1f}%)  cumulative: {cum_pct:5.1f}%")

    print(f"\n── Top 6 items share of total picks: "
          f"{sum(c for _, c in top10[:6]) / total_picks * 100:.1f}% ──")
    print(f"── Order size: mean={df['num_items'].mean():.2f}, "
          f"max={df['num_items'].max()}, min={df['num_items'].min()} ──")


if __name__ == "__main__":
    main()
