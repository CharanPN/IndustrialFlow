"""Apply quality rules to a batch, retaining original payloads for quarantine."""
import json
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime

from pipeline.config import FLAGS, FUTURE_ALLOWANCE, MAX_C, MIN_C
from pipeline.transform import normalize


@dataclass
class Batch:
    valid: list
    rejected: list
    report: dict


def validate(records, source, now=None):
    now = now or datetime.now(UTC)
    keys = ("udi", "product_id") if source == "historical" else ("reading_id",)
    seen, prepared, rejected, valid = set(), [], [], []
    counts = {key: Counter() for key in keys}
    for raw in records:
        signature = json.dumps(raw, sort_keys=True)
        if signature in seen:
            rejected.append({"source": source, "payload": raw, "reasons": ["exact_duplicate"]})
            continue
        seen.add(signature)
        row, reasons = normalize(raw, source)
        for key in keys:
            if key in row:
                counts[key][row[key]] += 1
        prepared.append((raw, row, reasons))

    for raw, row, reasons in prepared:
        for key in keys:
            if key in row and counts[key][row[key]] > 1:
                reasons.append(f"duplicate:{key}")
        for key in ("udi", "reading_id"):
            if key in row and row[key] <= 0:
                reasons.append(f"nonpositive:{key}")
        for key in ("rotational_speed_rpm", "torque_nm", "tool_wear_min"):
            if key in row and row[key] < 0:
                reasons.append(f"negative:{key}")
        for key in ("air_temperature_c", "process_temperature_c"):
            if key in row and not MIN_C <= row[key] <= MAX_C:
                reasons.append(f"temperature_range:{key}")
        for key in ("machine_failure", *FLAGS):
            if key in row and row[key] not in (0, 1):
                reasons.append(f"invalid_flag:{key}")
        if "product_type" in row and row["product_type"] not in ("L", "M", "H"):
            reasons.append("invalid_product_type")
        if "timestamp_utc" in row and row["timestamp_utc"] > now + FUTURE_ALLOWANCE:
            reasons.append("future_timestamp")
        if reasons:
            rejected.append({"source": source, "payload": raw, "reasons": reasons})
        else:
            valid.append(row)
    rules = Counter(reason for r in rejected for reason in r["reasons"])
    duplicates = sum(any(s == "exact_duplicate" or s.startswith("duplicate:") for s in r["reasons"])
                     for r in rejected)
    return Batch(valid, rejected, {"total": len(records), "valid": len(valid),
                                  "rejected": len(rejected), "duplicates": duplicates,
                                  "rules": dict(rules)})
