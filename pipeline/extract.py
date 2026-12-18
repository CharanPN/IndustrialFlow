"""Read historical CSV strings and archive simulated HTTP responses before parsing."""
import json
from datetime import UTC, datetime
from uuid import uuid4

import pandas as pd
import requests

from pipeline.config import HISTORICAL, FLAGS, MAX_ID, PAGE_SIZE


class ExtractionError(Exception):
    """Source could not be read safely."""


def read_csv(path):
    try:
        frame = pd.read_csv(path, dtype=str, keep_default_na=False, skip_blank_lines=False)
    except (OSError, ValueError) as exc:
        raise ExtractionError(f"Cannot read historical CSV {path}: {exc}") from exc
    if not isinstance(frame.index, pd.RangeIndex):
        raise ExtractionError("Historical CSV row has more fields than its header")
    missing = [k for k, v in HISTORICAL.items() if v not in FLAGS and k not in frame]
    if missing:
        raise ExtractionError(f"Missing required CSV columns: {', '.join(missing)}")
    return frame.to_dict("records")


def next_cursor(rows, previous):
    """A page must carry ordered integer cursors; otherwise resuming is unsafe."""
    ids = [row.get("reading_id") for row in rows if isinstance(row, dict)]
    if len(ids) != len(rows) or any(type(i) is not int or not previous < i <= MAX_ID for i in ids):
        raise ExtractionError("Page has a missing, invalid or non-advancing reading_id")
    if ids != sorted(ids):
        raise ExtractionError("Page reading_ids are out of order")
    return ids[-1] if ids else previous


def reject_non_json_number(token):
    raise ValueError(f"{token} is not a JSON number")


def fetch_api(url, after_id, raw_dir):
    records = []
    cursor = after_id
    raw_dir.mkdir(parents=True, exist_ok=True)
    while True:
        try:
            response = requests.get(url, params={"after_id": cursor, "limit": PAGE_SIZE}, timeout=15)
        except requests.RequestException as exc:
            raise ExtractionError(f"Simulated API request failed at cursor {cursor}: {exc}") from exc
        if response.status_code != 200:
            raise ExtractionError(f"Simulated API returned HTTP {response.status_code}")
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        (raw_dir / f"simulated_{stamp}_{uuid4().hex}.json").write_bytes(response.content)
        try:
            page = json.loads(response.content, parse_constant=reject_non_json_number)
        except (ValueError, UnicodeError) as exc:
            raise ExtractionError("Simulated API returned invalid JSON") from exc
        if not isinstance(page, dict) or not isinstance(page.get("readings"), list):
            raise ExtractionError("Expected an object containing a readings list")
        rows = page["readings"]
        cursor = next_cursor(rows, cursor)
        if not rows:
            return records
        records.extend(rows)
