"""Run each test in a unique schema inside a user-provided test database."""
import os
from uuid import uuid4

import pytest
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError

from pipeline.config import ROOT
from pipeline.load import database_run
from pipeline.validate import validate

pytestmark = pytest.mark.integration


@pytest.fixture
def engine():
    load_dotenv(ROOT / ".env")
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is unset")
    admin = create_engine(url)
    schema = "industrialflow_test_" + uuid4().hex
    with admin.begin() as conn:
        conn.exec_driver_sql(f"CREATE SCHEMA {schema}")
    db = create_engine(url, connect_args={"options": f"-csearch_path={schema}"})
    try:
        with db.connect() as conn:
            for _ in range(2):
                conn.exec_driver_sql((ROOT / "database/schema.sql").read_text())
        yield db
    finally:
        db.dispose()
        with admin.begin() as conn:
            conn.exec_driver_sql(f"DROP SCHEMA {schema} CASCADE")
        admin.dispose()


def scalar(engine, sql):
    with engine.connect() as conn:
        return conn.scalar(text(sql))


def batch(reading_id=1, torque=25):
    raw = dict(reading_id=reading_id, machine_id="SIM-A", timestamp="2024-01-01",
               air_temperature_c=20, process_temperature_c=30, rotational_speed_rpm=1000,
               torque_nm=torque, tool_wear_min=5)
    return validate([raw], "simulated")


def ingest(engine, data, cursor):
    with database_run(uuid4(), "simulated", engine) as db:
        previous = db.checkpoint()
        return previous, db.load({"simulated": data}, cursor)


def test_loading(engine):
    from pipeline.config import FIXTURE
    from pipeline.extract import read_csv
    with database_run(uuid4(), "all", engine) as db:
        db.checkpoint()
        loaded = db.load({"historical": validate(read_csv(FIXTURE), "historical"),
                          "simulated": batch()}, 1)
    assert loaded == 51
    assert scalar(engine, "SELECT count(*) FROM machines") == 1
    assert scalar(engine, "SELECT loaded_count FROM pipeline_runs WHERE status='success'") == 51
    with engine.connect() as conn:
        for query in (ROOT / "database/analytics.sql").read_text().split(";"):
            if query.strip():
                conn.exec_driver_sql(query).all()


def test_idempotency(engine):
    assert ingest(engine, batch(), 1) == (0, 1)
    assert ingest(engine, batch(), 1) == (1, 0)
    assert scalar(engine, "SELECT count(*) FROM sensor_readings") == 1
    assert scalar(engine, "SELECT count(*) FROM machines") == 1


def test_rollback(engine):
    ingest(engine, batch(), 1)
    broken = batch(2)
    broken.valid[0].update(machine_id="SIM-B", torque_nm=-1)
    with pytest.raises(IntegrityError):
        ingest(engine, broken, 2)
    assert scalar(engine, "SELECT count(*) FROM machines") == 1
    assert scalar(engine, "SELECT count(*) FROM sensor_readings") == 1
    assert scalar(engine, "SELECT last_reading_id FROM ingestion_checkpoints") == 1
    assert scalar(engine, "SELECT count(*) FROM pipeline_runs WHERE status='failed'") == 1


def test_checkpoint_and_quarantine(engine):
    assert ingest(engine, batch(3, -1), 3) == (0, 0)
    assert scalar(engine, "SELECT last_reading_id FROM ingestion_checkpoints") == 3
    assert scalar(engine, "SELECT payload->>'reading_id' FROM rejected_records") == "3"
    with pytest.raises(RuntimeError):
        with database_run(uuid4(), "simulated", engine) as db:
            assert db.checkpoint() == 3
            db.load({"simulated": batch(4)}, 4)
            raise RuntimeError("interrupted before commit")
    assert scalar(engine, "SELECT last_reading_id FROM ingestion_checkpoints") == 3
    assert scalar(engine, "SELECT count(*) FROM sensor_readings") == 0
