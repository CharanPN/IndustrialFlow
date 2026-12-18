"""Commit measurements, simulated assets, quarantines and cursor as one batch."""
import os
from contextlib import contextmanager

from dotenv import load_dotenv
from sqlalchemy import MetaData, Table, create_engine, func, select
from sqlalchemy.dialects.postgresql import insert

from pipeline.config import ROOT


def engine_from_env():
    load_dotenv(ROOT / ".env")
    url = os.getenv("DATABASE_URL", "")
    if not url.startswith("postgresql+psycopg://"):
        raise ValueError("Set DATABASE_URL to a postgresql+psycopg:// URL in .env")
    return create_engine(url, hide_parameters=True)


class Loader:
    def __init__(self, conn, run_id):
        self.conn = conn
        self.run_id = run_id
        self.metadata = MetaData()

    def table(self, name):
        return Table(name, self.metadata, autoload_with=self.conn)

    def checkpoint(self):
        table = self.table("ingestion_checkpoints")
        self.conn.execute(insert(table).values(source="simulated", last_reading_id=0)
                          .on_conflict_do_nothing())
        return self.conn.scalar(select(table.c.last_reading_id)
                                .where(table.c.source == "simulated").with_for_update())

    def insert_new(self, table_name, rows):
        if not rows:
            return 0
        table = self.table(table_name)
        key = list(table.primary_key)[0]
        statement = insert(table).on_conflict_do_nothing().returning(key)
        return len(self.conn.execute(statement, rows).all())

    def load(self, batches, cursor):
        loaded = rejected = 0
        for source, batch in batches.items():
            if source == "simulated":
                machines = sorted({r["machine_id"] for r in batch.valid})
                self.insert_new("machines", [{"machine_id": m} for m in machines])
                loaded += self.insert_new("sensor_readings", batch.valid)
            else:
                loaded += self.insert_new("historical_measurements", batch.valid)
            if batch.rejected:
                self.conn.execute(self.table("rejected_records").insert(),
                                  [dict(r, run_id=self.run_id) for r in batch.rejected])
                rejected += len(batch.rejected)
        if cursor is not None:
            checkpoints = self.table("ingestion_checkpoints")
            self.conn.execute(checkpoints.update().where(checkpoints.c.source == "simulated")
                              .values(last_reading_id=cursor, updated_at=func.clock_timestamp(),
                                      last_run_id=self.run_id))
        runs = self.table("pipeline_runs")
        self.conn.execute(runs.update().where(runs.c.run_id == self.run_id).values(
            ended_at=func.clock_timestamp(), status="success", loaded_count=loaded,
            rejected_count=rejected, source_counts={s: b.report for s, b in batches.items()}))
        return loaded


@contextmanager
def database_run(run_id, source, engine=None):
    owned = engine is None
    engine = engine if engine is not None else engine_from_env()
    try:
        with engine.begin() as conn:
            runs = Table("pipeline_runs", MetaData(), autoload_with=conn)
            conn.execute(runs.insert().values(run_id=run_id, source=source, status="running"))
        try:
            with engine.begin() as conn:
                yield Loader(conn, run_id)
        except Exception as exc:
            with engine.begin() as conn:
                conn.execute(runs.update().where(runs.c.run_id == run_id).values(
                    status="failed", ended_at=func.clock_timestamp(), error_message=str(exc)[:2000]))
            raise
    finally:
        if owned:
            engine.dispose()
