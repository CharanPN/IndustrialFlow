"""Paths, source contracts and quality thresholds."""
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CSV = DATA / "raw/ai4i2020.csv"
FIXTURE = ROOT / "tests/fixtures/synthetic_ai4i.csv"
SAMPLE = DATA / "sample/sensor_readings_sample.json"
MIN_C, MAX_C = -50, 200
KELVIN_OFFSET = 273.15
FUTURE_ALLOWANCE = timedelta(hours=24)
MAX_ID = 2**63 - 1
PAGE_SIZE = 10
FLAGS = ("twf", "hdf", "pwf", "osf", "rnf")
METRICS = ("air_temperature_c", "process_temperature_c", "rotational_speed_rpm",
           "torque_nm", "tool_wear_min")
HISTORICAL = dict(zip(
    ("UDI", "Product ID", "Type", "Air temperature [K]", "Process temperature [K]",
     "Rotational speed [rpm]", "Torque [Nm]", "Tool wear [min]", "Machine failure",
     *(flag.upper() for flag in FLAGS)),
    ("udi", "product_id", "product_type", *METRICS, "machine_failure", *FLAGS),
    strict=True,
))
SIMULATED = {"reading_id": "reading_id", "machine_id": "machine_id",
             "timestamp": "timestamp_utc", **{name: name for name in METRICS}}
