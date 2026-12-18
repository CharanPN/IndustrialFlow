"""Deterministic simulated sensor service. All machine IDs and readings are fictional."""
import json
from pathlib import Path

from fastapi import FastAPI, Query

SAMPLE = Path(__file__).resolve().parents[1] / "data/sample/sensor_readings_sample.json"
app = FastAPI(title="IndustrialFlow simulated sensor API")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/readings")
def readings(after_id: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=1000)):
    """Return up to limit distinct simulated IDs, including all tied records."""
    records = json.loads(SAMPLE.read_text(encoding="utf-8"))
    ids = sorted({row["reading_id"] for row in records if row["reading_id"] > after_id})
    selected = set(ids[:limit])
    return {"readings": sorted((r for r in records if r["reading_id"] in selected),
                               key=lambda r: r["reading_id"])}
