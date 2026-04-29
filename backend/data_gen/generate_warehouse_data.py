"""
generate_warehouse_data.py
Generates a skewed warehouse order history with:
  - 20,000 orders across a shared 60-SKU catalog
  - Strong long-tail SKU demand with realistic anchor products
  - Multi-segment customer behavior and affinity-based co-purchase patterns
  - Event days such as month-end servicing, bulk fleet days, and promotions
  - Time-of-day and day-of-week skew closer to real warehouse operations

Run: python data_gen/generate_warehouse_data.py
"""

from __future__ import annotations

import random
from collections import Counter
from datetime import datetime, timedelta
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import os 
import numpy as np
import pandas as pd

try:
    from warehouse.catalog import PRODUCTS
except ImportError:
    catalog_path = Path(__file__).resolve().parents[1] / "warehouse" / "catalog.py"
    spec = spec_from_file_location("warehouse_catalog", catalog_path)
    warehouse_catalog = module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(warehouse_catalog)
    PRODUCTS = warehouse_catalog.PRODUCTS

random.seed(42)
np.random.seed(42)

# Shared 60-SKU product catalog
CATALOG = PRODUCTS
OUTPUT_FILENAME = "warehouse_orders_v2.csv"
ORDER_COUNT = 20_000

ANCHOR_SKUS = {
    "Engine Oil",
    "Oil Filter",
    "Air Filter",
    "Fuel Filter",
    "Brake Pad",
    "Transmission Fluid",
    "Battery",
    "Brake Disc",
}

PROMO_SKUS = {
    "Cabin Filter",
    "Wiper Blade",
    "Windshield Washer Pump",
    "Headlight Bulb",
    "Tail Light",
}

FLEET_BULK_SKUS = {
    "Engine Oil",
    "Oil Filter",
    "Brake Pad",
    "Brake Disc",
    "Fuel Filter",
    "Battery",
    "Transmission Fluid",
    "Coolant",
}

RARE_SKUS = {
    "Door Actuator",
    "Knuckle Arm",
    "Gear Shift Cable",
    "Evaporator Core",
    "Fuse Box",
    "Wheel Cylinder",
}


def _build_item_weights() -> list[float]:
    # Zipf-like base demand for a realistic long tail.
    ranks = np.arange(1, len(CATALOG) + 1)
    zipf = (1 / np.power(ranks, 1.12)).astype(float)
    zipf /= zipf.sum()

    weights = {item: float(base) for item, base in zip(CATALOG, zipf)}

    for item in ANCHOR_SKUS:
        weights[item] *= 2.8
    for item in PROMO_SKUS:
        weights[item] *= 1.35
    for item in RARE_SKUS:
        weights[item] *= 0.25

    total = sum(weights.values())
    return [weights[item] / total for item in CATALOG]


ITEM_WEIGHTS = _build_item_weights()

# 20 affinity groups spanning old and new SKUs
AFFINITY_GROUPS = [
    ["Engine Oil", "Oil Filter", "Air Filter", "Cabin Filter"],
    ["Spark Plug", "Timing Belt", "Idler Pulley", "Serpentine Belt"],
    ["Brake Pad", "Brake Disc", "Brake Caliper", "ABS Sensor"],
    ["Battery", "Alternator", "Starter Motor", "Relay Switch"],
    ["Headlight Bulb", "Tail Light", "Horn", "Fuse Box"],
    ["Radiator", "Coolant", "Thermostat", "Water Pump"],
    ["Shock Absorber", "Tie Rod", "Ball Joint", "Control Arm"],
    ["Oxygen Sensor", "MAF Sensor", "Fuel Filter", "Injector Nozzle"],
    ["Clutch Plate", "Transmission Fluid", "Differential Oil", "Gear Shift Cable"],
    ["CV Joint", "Power Steering Fluid", "Steering Rack", "Knuckle Arm"],
    ["Fuel Pump", "Throttle Body", "EGR Valve", "Catalytic Converter"],
    ["Muffler", "Exhaust Pipe", "Oxygen Sensor"],
    ["AC Compressor", "Condenser", "Evaporator Core", "Blower Motor"],
    ["Door Actuator", "Window Regulator", "Side Mirror"],
    ["Windshield Washer Pump", "Wiper Blade"],
    ["Brake Master Cylinder", "Wheel Cylinder", "Brake Caliper"],
    ["Wheel Bearing", "Strut Mount", "Control Arm"],
    ["TPMS Sensor", "Wheel Bearing", "Knuckle Arm"],
    ["Fuel Filter", "Fuel Pump", "Injector Nozzle"],
    ["Fuse Box", "Relay Switch", "Horn"],
]

# Segment mix designed to keep basket sizes meaningful for path optimization
SEGMENTS = {
    "fleet": {"prob": 0.31, "size": (7, 14), "affinity_bias": 0.88},
    "garage": {"prob": 0.47, "size": (3, 8), "affinity_bias": 0.72},
    "urgent": {"prob": 0.22, "size": (1, 4), "affinity_bias": 0.35},
}

HOUR_WEIGHTS = {
    6: 0.05,
    7: 0.11,
    8: 0.15,
    9: 0.14,
    10: 0.11,
    11: 0.08,
    12: 0.05,
    13: 0.05,
    14: 0.06,
    15: 0.08,
    16: 0.07,
    17: 0.04,
    18: 0.01,
}
_HOURS = list(HOUR_WEIGHTS.keys())
_HOUR_PROBS = np.array(list(HOUR_WEIGHTS.values()))
_HOUR_PROBS /= _HOUR_PROBS.sum()

# 0=Mon ... 6=Sun
DOW_WEIGHTS = [0.24, 0.21, 0.18, 0.15, 0.12, 0.06, 0.04]


def _pick_segment() -> str:
    r = random.random()
    cumulative = 0.0
    for seg, cfg in SEGMENTS.items():
        cumulative += cfg["prob"]
        if r < cumulative:
            return seg
    return "garage"


def _event_profile(timestamp: datetime) -> dict:
    profile = {
        "name": "standard",
        "weight_boosts": {},
        "segment_boosts": {},
        "extra_items": 0,
        "affinity_boost": 0.0,
    }

    if timestamp.day >= 26:
        profile["name"] = "month_end_service"
        profile["weight_boosts"] = {
            "Engine Oil": 2.2,
            "Oil Filter": 2.0,
            "Air Filter": 1.8,
            "Brake Pad": 1.6,
            "Brake Disc": 1.4,
            "Fuel Filter": 1.5,
        }
        profile["segment_boosts"] = {"garage": 1.15, "fleet": 1.10}
        profile["extra_items"] = 1
        profile["affinity_boost"] = 0.08

    if timestamp.weekday() == 0 and timestamp.hour <= 10:
        profile["name"] = "fleet_bulk_day"
        profile["weight_boosts"] = {item: 2.1 for item in FLEET_BULK_SKUS}
        profile["segment_boosts"] = {"fleet": 1.45}
        profile["extra_items"] = 2
        profile["affinity_boost"] = 0.10

    if timestamp.weekday() in (5, 6):
        profile["segment_boosts"] = {"urgent": 1.20}
        profile["extra_items"] = max(profile["extra_items"] - 1, 0)

    # Light retail promo bursts around the middle of the month.
    if 12 <= timestamp.day <= 16 and 10 <= timestamp.hour <= 16:
        profile["name"] = "promo_window"
        profile["weight_boosts"] = {item: 1.8 for item in PROMO_SKUS}
        profile["segment_boosts"] = {"garage": 1.08, "urgent": 1.10}

    return profile


def _pick_items_weighted(n: int, exclude: list[str], weight_boosts: dict[str, float] | None = None) -> list[str]:
    pool = [p for p in CATALOG if p not in exclude]
    boosts = weight_boosts or {}
    weights = [ITEM_WEIGHTS[CATALOG.index(p)] * boosts.get(p, 1.0) for p in pool]
    total = sum(weights)
    norm_weights = [w / total for w in weights]
    chosen = np.random.choice(pool, size=min(n, len(pool)), replace=False, p=norm_weights)
    return list(chosen)


def generate_order(order_id: str, timestamp: datetime) -> dict:
    event = _event_profile(timestamp)

    segment_weights = []
    segment_names = list(SEGMENTS.keys())
    for seg in segment_names:
        base_prob = SEGMENTS[seg]["prob"]
        segment_weights.append(base_prob * event["segment_boosts"].get(seg, 1.0))
    segment_weights = np.array(segment_weights, dtype=float)
    segment_weights /= segment_weights.sum()
    segment = str(np.random.choice(segment_names, p=segment_weights))

    cfg = SEGMENTS[segment]
    size_min, size_max = cfg["size"]
    n_items = random.randint(size_min, size_max) + event["extra_items"]
    affinity_bias = min(0.97, cfg["affinity_bias"] + event["affinity_boost"])

    items: list[str] = []

    # Affinity-group picks
    if random.random() < affinity_bias and n_items >= 2:
        group = random.choice(AFFINITY_GROUPS)
        valid = [i for i in group if i in CATALOG]
        if valid:
            take = random.randint(min(2, len(valid)), len(valid))
            items = random.sample(valid, take)

    # Fill remaining with weighted random items
    remaining = n_items - len(items)
    if remaining > 0:
        items += _pick_items_weighted(remaining, exclude=items, weight_boosts=event["weight_boosts"])

    items = list(dict.fromkeys(items))[:n_items]

    return {
        "order_id": order_id,
        "timestamp": timestamp.strftime("%Y-%m-%d %H:%M:%S"),
        "segment": segment,
        "items": "|".join(sorted(items)),
        "num_items": len(items),
    }


def _random_timestamp(start_date: datetime) -> datetime:
    day_offset = random.randint(0, 364)
    candidate = start_date + timedelta(days=day_offset)
    dow = candidate.weekday()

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
    for i in range(1, ORDER_COUNT + 1):
        ts = _random_timestamp(start_date)
        records.append(generate_order(f"ORD-{i:04d}", ts))

    df = pd.DataFrame(records).sort_values("timestamp").reset_index(drop=True)

    os.makedirs("data", exist_ok=True)
    path = os.path.join("data", OUTPUT_FILENAME)
    df.to_csv(path, index=False)

    print(f"Generated {len(df)} warehouse orders -> {path}\n")
    print("Segment distribution")
    print(df["segment"].value_counts().to_string())

    all_items = [item for row in df["items"] for item in row.split("|")]
    counter = Counter(all_items)
    total_picks = sum(counter.values())
    top12 = counter.most_common(12)

    print("\nTop 12 most picked items")
    cumulative = 0
    for rank, (item, count) in enumerate(top12, 1):
        cumulative += count
        pct = count / total_picks * 100
        cum_pct = cumulative / total_picks * 100
        print(f"#{rank:2d} {item:<24s} {count:4d} picks ({pct:4.1f}%) cumulative: {cum_pct:5.1f}%")

    unique_seen = len(counter.keys())
    top5_share = sum(count for _, count in counter.most_common(5)) / total_picks * 100
    top10_share = sum(count for _, count in counter.most_common(10)) / total_picks * 100
    daily_counts = df.assign(order_day=pd.to_datetime(df["timestamp"]).dt.date)["order_day"].value_counts()
    print(f"\nCatalog coverage: {unique_seen}/{len(CATALOG)} SKUs appeared in generated orders")
    print(f"Top 5 SKU share: {top5_share:.1f}%")
    print(f"Top 10 SKU share: {top10_share:.1f}%")
    print(f"Daily order concentration: median={daily_counts.median():.0f}, p95={daily_counts.quantile(0.95):.0f}, max={daily_counts.max():.0f}")
    print(f"Order size: mean={df['num_items'].mean():.2f}, max={df['num_items'].max()}, min={df['num_items'].min()}")


if __name__ == "__main__":
    main()
