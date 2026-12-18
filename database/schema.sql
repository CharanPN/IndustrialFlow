BEGIN;

CREATE TABLE IF NOT EXISTS machines (
    machine_id text PRIMARY KEY CHECK (length(trim(machine_id)) > 0),
    source text NOT NULL DEFAULT 'simulated' CHECK (source = 'simulated')
);
COMMENT ON TABLE machines IS 'Simulated assets observed in the sensor API.';
COMMENT ON COLUMN machines.machine_id IS 'Fictional machine identifier assigned by the simulator.';

CREATE TABLE IF NOT EXISTS historical_measurements (
    udi bigint PRIMARY KEY CHECK (udi > 0),
    product_id text NOT NULL UNIQUE CHECK (length(trim(product_id)) > 0),
    product_type text NOT NULL CHECK (product_type IN ('L','M','H')),
    air_temperature_c double precision NOT NULL CHECK (air_temperature_c BETWEEN -50 AND 200),
    process_temperature_c double precision NOT NULL CHECK (process_temperature_c BETWEEN -50 AND 200),
    rotational_speed_rpm bigint NOT NULL CHECK (rotational_speed_rpm >= 0),
    torque_nm double precision NOT NULL CHECK (torque_nm >= 0 AND torque_nm < 'Infinity'::float8),
    tool_wear_min bigint NOT NULL CHECK (tool_wear_min >= 0),
    machine_failure smallint NOT NULL CHECK (machine_failure IN (0,1)),
    twf smallint NOT NULL CHECK (twf IN (0,1)),
    hdf smallint NOT NULL CHECK (hdf IN (0,1)),
    pwf smallint NOT NULL CHECK (pwf IN (0,1)),
    osf smallint NOT NULL CHECK (osf IN (0,1)),
    rnf smallint NOT NULL CHECK (rnf IN (0,1))
);
COMMENT ON TABLE historical_measurements IS 'UCI AI4I synthetic historical product measurements.';

CREATE TABLE IF NOT EXISTS sensor_readings (
    reading_id bigint PRIMARY KEY CHECK (reading_id > 0),
    machine_id text NOT NULL REFERENCES machines,
    timestamp_utc timestamptz NOT NULL,
    air_temperature_c double precision NOT NULL CHECK (air_temperature_c BETWEEN -50 AND 200),
    process_temperature_c double precision NOT NULL CHECK (process_temperature_c BETWEEN -50 AND 200),
    rotational_speed_rpm bigint NOT NULL CHECK (rotational_speed_rpm >= 0),
    torque_nm double precision NOT NULL CHECK (torque_nm >= 0 AND torque_nm < 'Infinity'::float8),
    tool_wear_min bigint NOT NULL CHECK (tool_wear_min >= 0)
);
COMMENT ON TABLE sensor_readings IS 'Simulated time-series readings from the local REST service.';
COMMENT ON COLUMN sensor_readings.timestamp_utc IS 'Simulated event instant normalized to UTC.';
CREATE INDEX IF NOT EXISTS ix_sensor_machine_time ON sensor_readings(machine_id, timestamp_utc);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id uuid PRIMARY KEY,
    started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    ended_at timestamptz,
    source text NOT NULL CHECK (source IN ('historical','simulated','all')),
    status text NOT NULL CHECK (status IN ('running','success','failed')),
    source_counts jsonb NOT NULL DEFAULT '{}',
    loaded_count integer NOT NULL DEFAULT 0 CHECK (loaded_count >= 0),
    rejected_count integer NOT NULL DEFAULT 0 CHECK (rejected_count >= 0),
    error_message text
);
CREATE TABLE IF NOT EXISTS rejected_records (
    rejection_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id uuid NOT NULL REFERENCES pipeline_runs,
    source text NOT NULL CHECK (source IN ('historical','simulated')),
    payload jsonb NOT NULL,
    reasons text[] NOT NULL CHECK (cardinality(reasons) > 0),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX IF NOT EXISTS ix_rejected_run ON rejected_records(run_id);
CREATE TABLE IF NOT EXISTS ingestion_checkpoints (
    source text PRIMARY KEY,
    last_reading_id bigint NOT NULL CHECK (last_reading_id >= 0),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    last_run_id uuid REFERENCES pipeline_runs
);
COMMENT ON COLUMN ingestion_checkpoints.last_reading_id IS 'Highest simulated ID durably processed, including quarantined rows.';
COMMIT;
