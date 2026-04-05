"""
Shared warehouse catalog and layout definitions.
"""

from __future__ import annotations

PRODUCTS: list[str] = [
    "Engine Oil",
    "Oil Filter",
    "Air Filter",
    "Spark Plug",
    "Brake Pad",
    "Wiper Blade",
    "Coolant",
    "Transmission Fluid",
    "Battery",
    "Headlight Bulb",
    "Tail Light",
    "Fuel Filter",
    "Timing Belt",
    "Alternator",
    "Starter Motor",
    "Radiator",
    "Thermostat",
    "Water Pump",
    "Power Steering Fluid",
    "Clutch Plate",
    "Shock Absorber",
    "CV Joint",
    "Tie Rod",
    "Ball Joint",
    "Brake Disc",
    "Exhaust Pipe",
    "Oxygen Sensor",
    "MAF Sensor",
    "Cabin Filter",
    "TPMS Sensor",
    "Control Arm",
    "Strut Mount",
    "Wheel Bearing",
    "Brake Caliper",
    "ABS Sensor",
    "Injector Nozzle",
    "Fuel Pump",
    "Throttle Body",
    "EGR Valve",
    "Catalytic Converter",
    "Muffler",
    "Serpentine Belt",
    "Idler Pulley",
    "AC Compressor",
    "Condenser",
    "Evaporator Core",
    "Blower Motor",
    "Door Actuator",
    "Horn",
    "Fuse Box",
    "Relay Switch",
    "Window Regulator",
    "Side Mirror",
    "Windshield Washer Pump",
    "Brake Master Cylinder",
    "Wheel Cylinder",
    "Steering Rack",
    "Knuckle Arm",
    "Differential Oil",
    "Gear Shift Cable",
]

GRID_AISLES = 10
GRID_SHELVES = 6


def build_layout(products: list[str]) -> dict[str, tuple[int, int]]:
    if len(products) != GRID_AISLES * GRID_SHELVES:
        raise ValueError("PRODUCTS size must match GRID_AISLES * GRID_SHELVES")
    return {
        item: (idx // GRID_SHELVES, idx % GRID_SHELVES)
        for idx, item in enumerate(products)
    }


WAREHOUSE_LAYOUT: dict[str, tuple[int, int]] = build_layout(PRODUCTS)

