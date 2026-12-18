"""Normalize historical and simulated fields while retaining raw records upstream."""
import math
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation

from pipeline.config import FLAGS, HISTORICAL, KELVIN_OFFSET, MAX_ID, SIMULATED

INT_FIELDS = {"udi", "reading_id", "machine_failure", *FLAGS, "tool_wear_min", "rotational_speed_rpm"}


def convert(name, value):
    if name in ("product_id", "product_type", "machine_id"):
        if not isinstance(value, str) or "\x00" in value:
            raise ValueError
        return value.strip()
    if name == "timestamp_utc":
        if not isinstance(value, str):
            raise ValueError
        stamp = datetime.fromisoformat(value)
        return (stamp if stamp.tzinfo else stamp.replace(tzinfo=UTC)).astimezone(UTC)
    number = Decimal(str(value))
    if not number.is_finite():
        raise ValueError
    if name in INT_FIELDS:
        if number != number.to_integral_value() or not -MAX_ID - 1 <= number <= MAX_ID:
            raise ValueError
        return int(number)
    result = float(number)
    if not math.isfinite(result):
        raise ValueError
    return result


def normalize(raw, source):
    mapping = HISTORICAL if source == "historical" else SIMULATED
    row, reasons = {}, []
    for original, name in mapping.items():
        value = raw.get(original)
        if value is None or (isinstance(value, str) and not value.strip()):
            if name in FLAGS:
                row[name] = 0
            else:
                reasons.append(f"missing:{name}")
            continue
        try:
            value = convert(name, value)
        except (ValueError, InvalidOperation, OverflowError):
            reasons.append(f"invalid_type:{name}" if name != "timestamp_utc" else "invalid_timestamp")
            continue
        if source == "historical" and name.endswith("_c"):
            if value < 0:
                reasons.append(f"below_absolute_zero:{name}")
            value = round(value - KELVIN_OFFSET, 10)
        row[name] = value
    return row, reasons
