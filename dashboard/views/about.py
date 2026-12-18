import streamlit as st

from components import architecture, title


def show():
    title("About IndustrialFlow", "Industrial Data Intelligence & ETL Monitoring Platform")
    st.write("IndustrialFlow brings historical product observations and simulated machine telemetry into PostgreSQL for batch analytics. Run audits connect each load to its validation outcomes.")
    architecture()
    a,b = st.columns(2)
    with a:
        st.subheader("Sources & storage")
        st.markdown("""
- **Historical measurements** retain UDI and product ID. AI4I supplies neither physical asset IDs nor event timestamps.
- **Machines and sensor readings** link fictional assets to timestamped simulated observations.
- **Pipeline runs, rejected records and ingestion checkpoints** track load outcomes, original invalid payloads and the last committed simulated ID.
""")
        st.subheader("Technology")
        st.write("Pandas and Requests extract inputs from CSV and a FastAPI simulator. SQLAlchemy and psycopg 3 load Supabase PostgreSQL. Streamlit and Plotly present cached read-only queries.")
        st.markdown("AI4I 2020 Predictive Maintenance Dataset (2020), UCI Machine Learning Repository. Introducing paper by Stephan Matzka. [Dataset and citation](https://doi.org/10.24432/C5HS5C) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)")
    with b:
        st.subheader("Quality & replay")
        st.write("Historical Kelvin values are converted to Celsius. Both sources require finite measurements, temperatures from −50 to 200 °C and nonnegative speed, torque and wear. Invalid IDs, conflicting duplicates and malformed or far-future timestamps go to quarantine. Simulated event times are normalized to UTC.")
        st.write("The loader commits a batch and its watermark together. Unique keys prevent duplicate inserts. A reading quarantined successfully can advance the cursor.")
        st.subheader("Verified implementation")
        st.write("The documented Supabase verification inserted 10,000 historical rows and 12 simulated readings, quarantined nine records and retained checkpoint 20 on replay. Six SQL analytics queries were checked. 32 unit tests passed. Four destructive integration tests remain unrun.")
    st.subheader("Known limitations")
    st.write("Batch views can lag ingestion by the two-minute cache interval. Analytics load this portfolio dataset into memory. Late corrections below the cursor need explicit reconciliation. The fixed 80 °C process alert is a demonstration rule.")
