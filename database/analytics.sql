-- 1. Measurement analytics
-- 1a. UCI historical measurements (one observation per UDI).
SELECT avg(air_temperature_c) AS avg_air_c, avg(process_temperature_c) AS avg_process_c,
       avg(rotational_speed_rpm) AS avg_rpm, avg(torque_nm) AS avg_torque_nm
FROM historical_measurements;

SELECT product_type, count(*) AS observations, 100 * avg(machine_failure) AS failure_pct
FROM historical_measurements GROUP BY product_type ORDER BY product_type;

-- 1b. Simulated series. For this demo a process temperature above 80 C is abnormal.
SELECT machine_id, count(*) AS hot_readings, max(process_temperature_c) AS peak_c
FROM sensor_readings WHERE process_temperature_c > 80 GROUP BY machine_id ORDER BY machine_id;

SELECT machine_id, date_trunc('hour', timestamp_utc AT TIME ZONE 'UTC') AS hour_utc,
       count(*) AS readings, avg(air_temperature_c) AS avg_air_c,
       avg(process_temperature_c) AS avg_process_c, avg(rotational_speed_rpm) AS avg_rpm,
       avg(torque_nm) AS avg_torque_nm, avg(tool_wear_min) AS avg_wear_min
FROM sensor_readings GROUP BY machine_id, hour_utc ORDER BY machine_id, hour_utc;

-- 2. Operational analytics. Processed includes repeat historical scans.
SELECT s.key AS source, sum((s.value->>'total')::bigint) AS processed,
       sum((s.value->>'rejected')::bigint) AS rejected
FROM pipeline_runs r CROSS JOIN LATERAL jsonb_each(r.source_counts) s
WHERE r.status = 'success' GROUP BY s.key ORDER BY s.key;

SELECT status, count(*) AS runs, avg(ended_at - started_at) AS avg_elapsed,
       sum(loaded_count) AS rows_inserted, sum(rejected_count) AS rows_quarantined
FROM pipeline_runs GROUP BY status ORDER BY status;
