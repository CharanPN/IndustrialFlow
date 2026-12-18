"""Run with python -m streamlit run dashboard/app.py from the repository root."""
import streamlit as st

from components import styles
from db import DatabaseUnavailable, read
from views import about, data_explorer, data_quality, machine_analytics, overview, pipeline_monitoring

st.set_page_config(page_title="IndustrialFlow", page_icon=":material/hub:", layout="wide")
styles()
pages = [st.Page(view.show, title=name, icon=f":material/{icon}:", url_path=slug, default=i == 0)
         for i, (view, name, icon, slug) in enumerate([
             (overview, "Overview", "space_dashboard", "overview"),
             (machine_analytics, "Machine Analytics", "monitoring", "machines"),
             (data_quality, "Data Quality", "fact_check", "quality"),
             (pipeline_monitoring, "Pipeline Monitoring", "conversion_path", "pipeline"),
             (data_explorer, "Data Explorer", "table_view", "explorer"),
             (about, "About IndustrialFlow", "info", "about"),
         ])]
selected = st.navigation(pages, position="hidden")
with st.sidebar:
    st.html('<div class="brand">Industrial<i>Flow</i></div>')
    st.caption("Industrial Data Intelligence & ETL Monitoring Platform")
    st.divider()
    for page in pages:
        st.page_link(page)
    st.divider()
    if st.button("Refresh data", icon=":material/refresh:", width="stretch",
                 help="Fetch fresh PostgreSQL results on this page."):
        read.clear()
    st.caption("Batch data · 2-minute query cache")
try:
    selected.run()
except DatabaseUnavailable:
    st.warning("Database results are unavailable. Check the local database connection and select Refresh data.")
