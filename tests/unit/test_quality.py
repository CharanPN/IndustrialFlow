import json
from datetime import UTC, datetime

import pytest

from pipeline import config, main
from pipeline.extract import read_csv
from pipeline.validate import validate
from simulator.sensor_api import readings


@pytest.fixture
def sensor():
    return json.loads(config.SAMPLE.read_text())[0]


@pytest.fixture
def historical():
    return read_csv(config.FIXTURE)[0]


@pytest.mark.parametrize("field,value,reason", [
    ("machine_id", None, "missing:machine_id"), ("machine_id", 3, "invalid_type:machine_id"),
    ("timestamp", "wrong", "invalid_timestamp"), ("timestamp", "2099-01-01", "future_timestamp"),
    ("rotational_speed_rpm", -1, "negative:rotational_speed_rpm"),
    ("rotational_speed_rpm", 1.2, "invalid_type:rotational_speed_rpm"),
    ("process_temperature_c", 201, "temperature_range:process_temperature_c"),
    ("air_temperature_c", -51, "temperature_range:air_temperature_c"),
    ("torque_nm", -0.1, "negative:torque_nm"), ("tool_wear_min", -1, "negative:tool_wear_min"),
    ("torque_nm", "NaN", "invalid_type:torque_nm"), ("reading_id", 0, "nonpositive:reading_id"),
])
def test_rules(sensor, field, value, reason):
    sensor[field] = value
    batch = validate([sensor], "simulated", datetime(2025, 1, 1, tzinfo=UTC))
    assert batch.rejected == [{"source": "simulated", "payload": sensor, "reasons": [reason]}]
    assert batch.report["rules"] == {reason: 1}


def test_historical(historical):
    del historical["TWF"]
    historical["OSF"] = ""
    row = validate([historical], "historical").valid[0]
    assert row["air_temperature_c"] == pytest.approx(295 - 273.15)
    assert row["process_temperature_c"] == pytest.approx(306 - 273.15)
    assert row["udi"] == 1 and row["twf"] == row["osf"] == 0
    historical.update({"Air temperature [K]": "-1", "Machine failure": "", "Type": "X", "HDF": "2"})
    reasons = validate([historical], "historical").rejected[0]["reasons"]
    assert set(reasons) == {"below_absolute_zero:air_temperature_c", "temperature_range:air_temperature_c",
                            "missing:machine_failure", "invalid_product_type", "invalid_flag:hdf"}


@pytest.mark.parametrize("timestamp", ["2024-01-01T01:00:00+01:00", "2024-01-01T00:00:00"])
def test_utc_and_celsius(sensor, timestamp):
    sensor["timestamp"] = timestamp
    row = validate([sensor], "simulated").valid[0]
    assert row["timestamp_utc"] == datetime(2024, 1, 1, tzinfo=UTC)
    assert row["air_temperature_c"] == sensor["air_temperature_c"]


def test_duplicates(historical):
    rows = [historical, historical.copy(), {**historical, "UDI": "2"}]
    batch = validate(rows, "historical")
    assert batch.report == {"total": 3, "valid": 0, "rejected": 3, "duplicates": 3,
                            "rules": {"exact_duplicate": 1, "duplicate:product_id": 2}}


def test_simulator_tie():
    page = readings(after_id=15, limit=1)
    assert [r["reading_id"] for r in page["readings"]] == [16, 16]


def test_dry_run(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA", tmp_path)
    assert main.main(["--dry-run"]) == 0
    report = json.loads(next((tmp_path / "reports").glob("*.json")).read_text())
    rejected = json.loads(next((tmp_path / "rejected").glob("*.json")).read_text())
    assert report["sources"]["historical"]["valid"] == 50
    assert len(rejected) == report["sources"]["simulated"]["rejected"] == 9


def test_external_csv_preserved(tmp_path, monkeypatch):
    external = tmp_path / "external.csv"
    external.write_bytes(config.FIXTURE.read_bytes())
    monkeypatch.setattr(config, "DATA", tmp_path / "data")
    assert main.main(["--dry-run", "--source", "historical", "--csv-path", str(external)]) == 0
    archived, = (config.DATA / "raw").glob("*.csv")
    assert archived.read_bytes() == external.read_bytes()
