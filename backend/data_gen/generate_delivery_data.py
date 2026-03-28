"""
generate_delivery_data.py
Generates simulated delivery dataset using real Pune pincode centroids.
  - 30 real Pune area pincodes with lat/lon and area names
  - Zone-based traffic (central > midtown > suburban)
  - Hour-of-day demand curve (rush hours heavier)
  - Package weight/volume for future capacity-constrained VRP
  - Jitter within pincode area for realism (not all deliveries at exact centroid)
  - Non-linear congestion: central zone + distance > 8km doubles traffic impact
  - Delivery attempt number: 85% first attempt, 12% second, 3% third
  - Road closure binary (1% of trips): adds 20–45 min unconditionally
  - Zone-specific bimodal intercepts for hospital / IT-park pincodes

Run: python data_gen/generate_delivery_data.py
"""

import pandas as pd
import numpy as np
import os

np.random.seed(42)

# ── Depot: Pune Camp area (common logistics hub) ──────────────────────────────
DEPOT = {"lat": 18.5204, "lon": 73.8567, "name": "Pune Camp Depot"}

# ── Real Pune pincode centroids ───────────────────────────────────────────────
# Source: India Post / OpenDataSoft public records
# zone: "central" | "midtown" | "suburban"
PUNE_PINCODES = [
    {"pincode": "411001", "area": "Pune City (Camp)",        "lat": 18.5196, "lon": 73.8554, "zone": "central"},
    {"pincode": "411002", "area": "Shivajinagar",            "lat": 18.5314, "lon": 73.8446, "zone": "central"},
    {"pincode": "411003", "area": "Pune Station",            "lat": 18.5287, "lon": 73.8741, "zone": "central"},
    {"pincode": "411004", "area": "Kothrud",                 "lat": 18.5074, "lon": 73.8076, "zone": "midtown"},
    {"pincode": "411005", "area": "Deccan Gymkhana",         "lat": 18.5167, "lon": 73.8407, "zone": "central"},
    {"pincode": "411006", "area": "Sadashiv Peth",           "lat": 18.5135, "lon": 73.8540, "zone": "central"},
    {"pincode": "411007", "area": "Bibvewadi",               "lat": 18.4762, "lon": 73.8573, "zone": "midtown"},
    {"pincode": "411008", "area": "Swargate",                "lat": 18.5013, "lon": 73.8544, "zone": "central"},
    {"pincode": "411009", "area": "Navi Peth",               "lat": 18.5050, "lon": 73.8612, "zone": "central"},
    {"pincode": "411011", "area": "Hadapsar",                "lat": 18.5089, "lon": 73.9260, "zone": "suburban"},
    {"pincode": "411013", "area": "Ghorpadi",                "lat": 18.5315, "lon": 73.8975, "zone": "midtown"},
    {"pincode": "411014", "area": "Wanowrie",                "lat": 18.4872, "lon": 73.8958, "zone": "midtown"},
    {"pincode": "411015", "area": "Dhanori",                 "lat": 18.5733, "lon": 73.9013, "zone": "suburban"},
    {"pincode": "411016", "area": "Pimpri",                  "lat": 18.6298, "lon": 73.7997, "zone": "suburban"},
    {"pincode": "411017", "area": "Chinchwad",               "lat": 18.6488, "lon": 73.7994, "zone": "suburban"},
    {"pincode": "411018", "area": "Pimpri Colony",           "lat": 18.6194, "lon": 73.8001, "zone": "suburban"},
    {"pincode": "411019", "area": "Nigdi",                   "lat": 18.6599, "lon": 73.7696, "zone": "suburban"},
    {"pincode": "411020", "area": "Aundh",                   "lat": 18.5590, "lon": 73.8078, "zone": "midtown"},
    {"pincode": "411021", "area": "Baner",                   "lat": 18.5590, "lon": 73.7868, "zone": "midtown"},
    {"pincode": "411022", "area": "Pashan",                  "lat": 18.5330, "lon": 73.7965, "zone": "midtown"},
    {"pincode": "411027", "area": "Karve Road",              "lat": 18.4969, "lon": 73.8280, "zone": "midtown"},
    {"pincode": "411028", "area": "Warje",                   "lat": 18.4796, "lon": 73.8101, "zone": "midtown"},
    {"pincode": "411030", "area": "Katraj",                  "lat": 18.4530, "lon": 73.8614, "zone": "suburban"},
    {"pincode": "411033", "area": "Yerawada",                "lat": 18.5498, "lon": 73.8948, "zone": "midtown"},
    {"pincode": "411036", "area": "Viman Nagar",             "lat": 18.5679, "lon": 73.9143, "zone": "midtown"},
    {"pincode": "411037", "area": "Kalyani Nagar",           "lat": 18.5458, "lon": 73.9032, "zone": "midtown"},
    {"pincode": "411041", "area": "Mundhwa",                 "lat": 18.5306, "lon": 73.9297, "zone": "suburban"},
    {"pincode": "411043", "area": "Wagholi",                 "lat": 18.5777, "lon": 73.9769, "zone": "suburban"},
    {"pincode": "411045", "area": "Kondhwa",                 "lat": 18.4680, "lon": 73.8900, "zone": "suburban"},
    {"pincode": "411046", "area": "Undri",                   "lat": 18.4511, "lon": 73.9063, "zone": "suburban"},
]

# ── Zone traffic characteristics ──────────────────────────────────────────────
ZONE_TRAFFIC = {
    "central":  {"base_traffic": 3, "rush_hour_prob": 0.55},  # mostly high traffic
    "midtown":  {"base_traffic": 2, "rush_hour_prob": 0.40},
    "suburban": {"base_traffic": 1, "rush_hour_prob": 0.20},
}

# ── Hour-of-day demand weights ────────────────────────────────────────────────
HOUR_PROBS = {
    8: 0.04, 9: 0.09, 10: 0.12, 11: 0.11,
   12: 0.08, 13: 0.09, 14: 0.10, 15: 0.11,
   16: 0.10, 17: 0.08, 18: 0.05, 19: 0.03,
}
_HOURS = list(HOUR_PROBS.keys())
_HOUR_P = np.array(list(HOUR_PROBS.values()))
_HOUR_P /= _HOUR_P.sum()

# ── Zone-specific bimodal intercepts ─────────────────────────────────────────
# Hospital pincodes: high receiving volume → extra wait time (+5 min mean)
HOSPITAL_PINCODES = {"411001", "411003", "411008"}
# IT-park pincodes: security check + parking → extra wait (+8 min mean)
IT_PARK_PINCODES  = {"411036", "411041", "411043"}


def haversine(lat1, lon1, lat2, lon2):
    R = 6371.0
    phi1, phi2 = np.radians(lat1), np.radians(lat2)
    dphi = np.radians(lat2 - lat1)
    dlambda = np.radians(lon2 - lon1)
    a = np.sin(dphi / 2) ** 2 + np.cos(phi1) * np.cos(phi2) * np.sin(dlambda / 2) ** 2
    return 2 * R * np.arcsin(np.sqrt(a))


def zone_intercept_for(pincode: str) -> float:
    """Return a bimodal delivery-time intercept (minutes) for special zones."""
    if pincode in HOSPITAL_PINCODES:
        # Bimodal: either a quick handoff OR a long wait at receiving bay
        return float(np.random.choice(
            [np.random.normal(3, 1), np.random.normal(12, 2)],
            p=[0.55, 0.45],
        ))
    if pincode in IT_PARK_PINCODES:
        # Bimodal: badge-in smoothly OR long security queue
        return float(np.random.choice(
            [np.random.normal(4, 1.5), np.random.normal(15, 3)],
            p=[0.60, 0.40],
        ))
    return 0.0


def simulate_duration(
    distance_km: float,
    hour: int,
    traffic_level: int,
    zone: str,
    delivery_attempt_no: int,
    road_closure: int,
    z_intercept: float,
) -> float:
    """Simulate realistic delivery duration in minutes with structural noise."""
    base_rate = 3.2           # min/km at free flow
    is_rush = (8 <= hour <= 10) or (17 <= hour <= 20)
    rush_factor = 1.45 if is_rush else 1.0
    traffic_factor = {1: 1.0, 2: 1.35, 3: 1.80}[traffic_level]

    # ── Non-linear congestion: central zone + far destination ─────────────────
    # Beyond 8 km in the central zone roads are grid-locked; impact doubles.
    if zone == "central" and distance_km > 8.0:
        traffic_factor = min(traffic_factor * 2.0, 5.0)

    duration = distance_km * base_rate * rush_factor * traffic_factor
    duration += np.random.normal(loc=7.5, scale=2.0)           # load/address overhead
    duration += np.random.normal(loc=0, scale=distance_km * 0.12)  # route noise

    # ── Delivery attempt penalty ──────────────────────────────────────────────
    if delivery_attempt_no == 2:
        duration += np.random.uniform(15, 25)   # return trip + wait
    elif delivery_attempt_no >= 3:
        duration += np.random.uniform(25, 40)   # extended retry cost

    # ── Road closure: unconditional hard delay ────────────────────────────────
    if road_closure:
        duration += np.random.uniform(20, 45)

    # ── Zone-specific bimodal intercept ──────────────────────────────────────
    duration += z_intercept

    return max(4.0, round(duration, 2))


def main():
    n = 500
    records = []

    for i in range(n):
        # Sample a pincode, weighted toward central areas (more deliveries downtown)
        zone_weights = {"central": 3.0, "midtown": 2.0, "suburban": 1.0}
        weights = np.array([zone_weights[p["zone"]] for p in PUNE_PINCODES])
        weights /= weights.sum()
        pc = PUNE_PINCODES[np.random.choice(len(PUNE_PINCODES), p=weights)]

        # Jitter within ~500m radius of pincode centroid for realism
        jitter_lat = np.random.normal(0, 0.0035)
        jitter_lon = np.random.normal(0, 0.0040)
        lat = round(pc["lat"] + jitter_lat, 6)
        lon = round(pc["lon"] + jitter_lon, 6)

        # Traffic: zone-based base + chance of rush hour spike
        zt = ZONE_TRAFFIC[pc["zone"]]
        hour = int(np.random.choice(_HOURS, p=_HOUR_P))
        is_rush = (8 <= hour <= 10) or (17 <= hour <= 20)
        if is_rush and np.random.random() < zt["rush_hour_prob"]:
            traffic_level = min(3, zt["base_traffic"] + 1)
        else:
            traffic_level = zt["base_traffic"]

        distance_km = round(haversine(DEPOT["lat"], DEPOT["lon"], lat, lon), 3)

        # ── NEW: delivery attempt (85 / 12 / 3 split) ────────────────────────
        delivery_attempt_no = int(np.random.choice([1, 2, 3], p=[0.85, 0.12, 0.03]))

        # ── NEW: road closure (1% of trips) ──────────────────────────────────
        road_closure = int(np.random.random() < 0.01)

        # ── NEW: zone-specific bimodal intercept ──────────────────────────────
        z_intercept = round(zone_intercept_for(pc["pincode"]), 2)

        duration = simulate_duration(
            distance_km, hour, traffic_level,
            pc["zone"], delivery_attempt_no, road_closure, z_intercept,
        )

        # Package attributes (useful for future capacity-constrained VRP)
        pkg_weight_kg = round(max(0.5, np.random.exponential(scale=3.0)), 2)
        pkg_volume_l  = round(max(1.0, np.random.exponential(scale=6.0)), 2)

        records.append({
            "delivery_id":           f"DEL-{i+1:04d}",
            "pincode":               pc["pincode"],
            "area":                  pc["area"],
            "zone":                  pc["zone"],
            "latitude":              lat,
            "longitude":             lon,
            "distance_km":           distance_km,
            "hour_of_day":           hour,
            "traffic_level":         traffic_level,
            "delivery_attempt_no":   delivery_attempt_no,
            "road_closure":          road_closure,
            "zone_intercept":        z_intercept,
            "actual_duration_min":   duration,
            "package_weight_kg":     pkg_weight_kg,
            "package_volume_l":      pkg_volume_l,
            "depot_lat":             DEPOT["lat"],
            "depot_lon":             DEPOT["lon"],
        })

    df = pd.DataFrame(records)

    os.makedirs("data", exist_ok=True)
    path = os.path.join("data", "delivery_data.csv")
    df.to_csv(path, index=False)

    # ── Summary ────────────────────────────────────────────────────────────────
    print(f"✅ Generated {len(df)} delivery records → {path}\n")
    print("── Zone distribution ──")
    print(df["zone"].value_counts().to_string())
    print("\n── Delivery attempt distribution ──")
    print(df["delivery_attempt_no"].value_counts().sort_index().to_string())
    print(f"\n── Road closures ──")
    print(f"  Count: {df['road_closure'].sum()}  ({df['road_closure'].mean()*100:.1f}%)")
    print("\n── Zone intercept stats (min) ──")
    print(df["zone_intercept"].describe().round(2).to_string())
    print("\n── Top 10 delivery areas ──")
    print(df["area"].value_counts().head(10).to_string())
    print(f"\n── Distance stats (km) ──")
    print(df["distance_km"].describe().round(2).to_string())
    print(f"\n── Duration stats (min) ──")
    print(df["actual_duration_min"].describe().round(2).to_string())


if __name__ == "__main__":
    main()
