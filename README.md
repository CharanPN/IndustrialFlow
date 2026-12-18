# IndustrialFlow

![Python](https://img.shields.io/badge/Python-3.13-3776AB) ![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Supabase-336791) ![Streamlit](https://img.shields.io/badge/Streamlit-dashboard-FF4B4B) ![Plotly](https://img.shields.io/badge/Plotly-analytics-3F4F75)

IndustrialFlow is a batch ETL pipeline and read-only analytics dashboard for industrial measurements. It combines historical product observations from the UCI AI4I dataset with timestamped readings from a simulated REST API. Each source keeps its own identity, units and time semantics.

## Live dashboard

[![Open IndustrialFlow on Streamlit](https://img.shields.io/badge/Streamlit-Live_dashboard-FF4B4B?logo=streamlit&logoColor=white)](https://industrialflow.streamlit.app/)

[Open the live dashboard](https://industrialflow.streamlit.app/) to explore stored measurements, data quality and ETL run history.

![IndustrialFlow overview showing stored measurements and pipeline activity](docs/dashboard-overview.png)

## Key features

- **Machine analytics** explores failure rates, temperatures, speed, torque and wear by product type. A separate simulated tab traces individual assets over UTC time windows.
- **Data quality** reconciles scanned inputs, accepted rows and rejections. Each rejection carries validation reasons. The public dashboard shows raw payloads only when they match the committed simulated fixture.
- **Pipeline monitoring** compares scans, inserts, rejections and durations by run and shows the committed ingestion checkpoint.
- **Data explorer** provides literal search, filtering, stable sorting and paginated CSV exports across six tables. The overview and project guide complete the six-page dashboard.

![Simulated machine telemetry and process temperature threshold in the running application](docs/dashboard-machines.png)

## Architecture and workflow

```mermaid
flowchart LR
    U[UCI CSV] --> E[Extract and preserve originals]
    A[Simulated REST API] -->|Pages after checkpoint| E
    E --> T[Normalize units and types]
    T --> V[Validate and detect duplicates]
    V -->|Accepted| P[(PostgreSQL)]
    V -->|Rejected payload and reasons| Q[Quarantine]
    Q --> P
    P --> C[Committed API checkpoint]
    C --> A
    P --> S[SQL analytics]
    P -->|Read-only queries| D[Streamlit and Plotly]
```

1. Pandas reads historical fields as strings. Requests archives each simulated response before parsing it.
2. The pipeline converts historical Kelvin temperatures to Celsius, normalizes simulated timestamps to UTC and checks mandatory fields, types and ranges. Missing historical failure-mode flags default to zero. Conflicting identifiers are quarantined.
3. One database transaction stores measurements, quarantined rows, successful run metadata and the simulated watermark. The watermark advances through durably handled rejections. Unique keys make a replay safe.
4. SQL summarizes historical failure rates and simulated time-series readings. The dashboard separately reports stored measurements and scans across successful runs, including replays.

| Table | Grain and purpose |
|---|---|
| `historical_measurements` | One UDI with a unique product identifier. Historical rows have no physical machine ID or event timestamp. |
| `machines` | One simulated asset. |
| `sensor_readings` | One simulated reading ID with asset FK, UTC timestamp and five measurements. |
| `pipeline_runs` | One execution attempt with start/end times, status and source counts. |
| `rejected_records` | One quarantined input per run with its source, payload and validation reasons. |
| `ingestion_checkpoints` | Last durably processed simulated reading ID and its owning run. |

## Verified results

| Check | Recorded result |
|---|---|
| Stored measurements | **10,012** total: 10,000 historical observations and 12 simulated readings from three simulated machines |
| Quarantine | Nine simulated records |
| Replay | Two successful ETL runs, zero duplicate insertions on replay |
| Analytics | Six SQL analytics queries verified against the stored data |
| Tests | 32 unit tests passed. Four destructive PostgreSQL integration tests remain unrun. |

## Run locally on Windows

From the project root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pipeline.main --dry-run
.\.venv\Scripts\python.exe -m pytest tests/unit -q
```

The dry run uses committed synthetic fixtures and writes local quality reports. For database-backed operation, create a local `.env` from the template on first setup and fill in the connection for your own database. For the dashboard alone, use a database that already contains the six application tables.

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py
```

To populate **your own development database**, apply the schema, download the UCI source and start the simulator. The example assumes a local database named `industrialflow` and a role named `postgres`.

```powershell
psql -U postgres -d postgres -c "CREATE DATABASE industrialflow"
psql -v ON_ERROR_STOP=1 -U postgres -d industrialflow -f database/schema.sql
.\.venv\Scripts\python.exe scripts/download_dataset.py
.\.venv\Scripts\python.exe -m uvicorn simulator.sensor_api:app --host 127.0.0.1 --port 8000
```

In another terminal, run the load and analytics:

```powershell
.\.venv\Scripts\python.exe -m pipeline.main --source all
psql -v ON_ERROR_STOP=1 -U postgres -d industrialflow -f database/analytics.sql
```

The dashboard reads PostgreSQL and the versioned simulated fixture. It needs neither the simulator process nor downloaded data, quarantine files or local reports.

## Deploy on Streamlit Community Cloud

**1. Create a dedicated login.** Using an administrative connection to the Supabase project, create this role once. This configuration assumes the `postgres` database and the application's `public` schema. Use a fresh role without inherited memberships.

```sql
CREATE ROLE industrialflow_reader LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
    NOINHERIT NOREPLICATION NOBYPASSRLS;
ALTER ROLE industrialflow_reader SET default_transaction_read_only = on;
GRANT CONNECT ON DATABASE postgres TO industrialflow_reader;
GRANT USAGE ON SCHEMA public TO industrialflow_reader;
GRANT SELECT ON public.historical_measurements, public.sensor_readings, public.machines,
    public.rejected_records, public.ingestion_checkpoints TO industrialflow_reader;
GRANT SELECT (run_id, started_at, ended_at, status, source, loaded_count,
    rejected_count, source_counts) ON public.pipeline_runs TO industrialflow_reader;
```

In an administrative **psql** session, use the following prompt to set a strong password without putting it in SQL text or shell history:

```text
\password industrialflow_reader
```

Verify the reader can see the approved demonstration rows, including on tables protected by row-level security. If the dataset needs an RLS policy, scope a SELECT policy to this role and the intended rows. Keep RLS enabled where configured. Check effective permissions, including grants through PUBLIC. For this project the following query should return **no rows** when run by the administrator:

```sql
SELECT t, p FROM unnest(ARRAY['public.historical_measurements','public.sensor_readings',
 'public.machines','public.rejected_records','public.pipeline_runs','public.ingestion_checkpoints']) AS tables(t)
CROSS JOIN unnest(ARRAY['INSERT','UPDATE','DELETE','TRUNCATE','TRIGGER',
 'REFERENCES']) AS privileges(p)
WHERE has_table_privilege('industrialflow_reader', t, p);
```

Also verify `has_schema_privilege('industrialflow_reader','public','CREATE')` and `has_column_privilege('industrialflow_reader','public.pipeline_runs','error_message','SELECT')` are false. Restrict inherited grants if these checks reveal broader access. The dashboard checks the connected role on hosted startup and runs its fixed queries inside read-only transactions. The public UI exposes no SQL console or ETL job controls. [Supabase database roles](https://supabase.com/docs/guides/database/postgres/roles)

**2. Configure the app.** In Streamlit Community Cloud, choose **Create app → Yup, I have an app**. Enter the settings below. [Community Cloud deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)

| Setting | Value |
|---|---|
| Repository | `CharanPN/IndustrialFlow` |
| Branch | `main` |
| Main file path | `dashboard/app.py` |
| Advanced settings → Python version | `3.13` |
| Dependencies | Root `requirements.txt` |
| Sharing | Public, once the reader and data review are complete |

**3. Set the secret and deploy.** Use the project's Session Pooler hostname and port from Supabase's Connect dialog. Substitute the reader username with its project-reference suffix, and percent-encode the password. Enter this placeholder format in **Advanced settings → Secrets**:

```toml
DATABASE_URL = "postgresql+psycopg://industrialflow_reader.PROJECT_REF:ENCODED_PASSWORD@POOLER_HOST:5432/postgres?sslmode=require"
```

Cloud needs only the reader credential. Keep ETL and integration-test credentials local. A top-level `DASHBOARD_DATABASE_URL` is also supported and takes precedence within the same configuration source. After deployment, open the app while signed out and check the overview, both analytics tabs, quarantine, execution history and CSV export. Use the actual working URL for the live link. [Community Cloud secrets](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management)

## Dataset and limitations

*AI4I 2020 Predictive Maintenance Dataset* (2020), UCI Machine Learning Repository, DOI 10.24432/C5HS5C. The introducing paper is by Stephan Matzka. The dataset is distributed under CC BY 4.0. IndustrialFlow renames columns and converts temperatures in derived observations. The simulator and test CSV are independently generated fixtures. [UCI dataset and citation](https://doi.org/10.24432/C5HS5C) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

The ETL processes bounded batches in memory. The simulated feed assumes immutable increasing IDs, so late corrections need reconciliation. Separate dashboard queries can reflect different batches while ingestion is active, and cached data can lag by two minutes. Keep the public database limited to data approved for release. Inspect new sources before ingesting them. The integration suite creates and drops test schemas and requires a separate disposable database.
