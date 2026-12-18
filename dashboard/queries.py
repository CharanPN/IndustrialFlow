"""Fixed dashboard SELECTs and allowlisted explorer columns."""
from db import ROOT, read

METRICS = ["air_temperature_c", "process_temperature_c", "rotational_speed_rpm",
           "torque_nm", "tool_wear_min"]
MODES = ["twf", "hdf", "pwf", "osf", "rnf"]
TABLES = {
    "historical_measurements": ["udi", "product_id", "product_type", *METRICS, "machine_failure", *MODES],
    "sensor_readings": ["reading_id", "machine_id", "timestamp_utc", *METRICS],
    "machines": ["machine_id", "source"],
    "pipeline_runs": ["run_id", "started_at", "ended_at", "status", "source", "loaded_count", "rejected_count", "source_counts"],
    "rejected_records": ["rejection_id", "run_id", "created_at", "source", "reasons", "payload"],
    "ingestion_checkpoints": ["source", "last_reading_id", "updated_at", "last_run_id"],
}


def public_relation(table):
    # Apply the same projection before display, search, sorting and CSV export.
    if table == "rejected_records":
        fixture = (ROOT / "data/sample/sensor_readings_sample.json").read_text(encoding="utf-8")
        return """(SELECT rejection_id, run_id, created_at, source, reasons,
                 CASE WHEN source='simulated' AND payload IN
                    (SELECT value FROM jsonb_array_elements(CAST(:fixture AS jsonb)))
                 THEN payload ELSE '{"visibility":"withheld"}'::jsonb END AS payload
                 FROM public.rejected_records) AS quarantine""", {"fixture": fixture}
    return f"public.{table}", {}


def records(table):
    cols = TABLES[table]
    relation, params = public_relation(table)
    return read(f"SELECT {', '.join(cols)} FROM {relation} ORDER BY {cols[0]}", params)


def counts():
    return read("""SELECT (SELECT count(*) FROM historical_measurements) AS historical,
                (SELECT count(*) FROM sensor_readings) AS simulated,
                (SELECT count(*) FROM machines) AS machines,
                (SELECT count(*) FROM rejected_records) AS rejected,
                (SELECT count(*) FROM pipeline_runs WHERE status='success') AS successful""").iloc[0]


def runs():
    return read("""SELECT run_id::text, started_at, ended_at, source, status,
        extract(epoch FROM ended_at-started_at)::float8 AS seconds,
        (source_counts->'historical'->>'total')::bigint AS historical,
        (source_counts->'simulated'->>'total')::bigint AS simulated,
        loaded_count, rejected_count FROM pipeline_runs ORDER BY started_at DESC, run_id DESC""")


def quality():
    return read("""SELECT src.key AS source, sum((src.value->>'total')::bigint)::bigint AS scanned,
        sum((src.value->>'valid')::bigint)::bigint AS valid,
        sum((src.value->>'rejected')::bigint)::bigint AS rejected
        FROM pipeline_runs CROSS JOIN LATERAL jsonb_each(source_counts) src
        WHERE status='success' GROUP BY src.key ORDER BY src.key""")


def explore(table, sort, descending, search, size, page, category=None, value=None):
    cols = TABLES[table]
    if sort not in cols or size not in (25, 50, 100) or (category and category not in cols):
        raise ValueError("Unsupported explorer option")
    # Identifiers come exclusively from TABLES. User values stay bound parameters.
    relation, params = public_relation(table)
    conditions = []
    if search:
        text_fields = ", ".join(f"{c}::text" for c in cols)
        conditions.append(f"strpos(lower(concat_ws(' ', {text_fields})), lower(:search)) > 0")
        params["search"] = search
    if category and value is not None:
        conditions.append(f"{category}::text = :category")
        params["category"] = value
    where = " WHERE " + " AND ".join(conditions) if conditions else ""
    total = int(read(f"SELECT count(*) AS n FROM {relation}{where}", params).iloc[0, 0])
    pages = max(1, (total + size - 1) // size)
    current = min(max(1, page), pages)
    direction = "DESC" if descending else "ASC"
    order = f"{sort} {direction} NULLS LAST"
    if sort != cols[0]:
        order += f", {cols[0]}"
    rows = read(f"SELECT {', '.join(cols)} FROM {relation}{where} ORDER BY {order} LIMIT :size OFFSET :offset",
                {**params, "size": size, "offset": (current - 1) * size})
    return rows, total, pages, current
