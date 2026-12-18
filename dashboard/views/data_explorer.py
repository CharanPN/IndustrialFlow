import streamlit as st

import queries as q
from components import export, table, title

FILTERS = {"historical_measurements": ("product_type", ["H","L","M"]),
           "sensor_readings": ("machine_id", None), "machines": ("source", ["simulated"]),
           "pipeline_runs": ("status", ["success","failed","running"]),
           "rejected_records": ("source", ["simulated","historical"]),
           "ingestion_checkpoints": ("source", ["simulated"])}


def show():
    title("Data explorer", "Browse stored records and export the current filtered page.")
    name = st.selectbox("Dataset", list(q.TABLES), format_func=lambda x:x.replace("_"," ").title())
    cols = q.TABLES[name]
    a,b,c = st.columns([2,1,1])
    query = a.text_input("Search all displayed fields", max_chars=200)
    field, values = FILTERS[name]
    if values is None:
        values = q.records("machines").machine_id.tolist()
    choice = b.selectbox(field.replace("_"," ").title(), ["All",*values], key=f"category_{name}")
    size = c.selectbox("Rows per page", [25,50,100])
    a,b,c = st.columns(3)
    sort = a.selectbox("Sort by", cols, key=f"sort_{name}")
    descending = b.selectbox("Direction", ["Ascending","Descending"]) == "Descending"
    signature = (name,query,choice,size,sort,descending)
    if st.session_state.get("explorer_filters") != signature:
        st.session_state.explorer_filters = signature
        st.session_state.explorer_page = 1
    page = st.session_state.get("explorer_page",1)
    data,total,pages,current = q.explore(name,sort,descending,query,size,page,field,
                                         None if choice=="All" else choice)
    if st.session_state.get("explorer_page",1) != current:
        st.session_state.explorer_page = current
    c.number_input("Page",min_value=1,max_value=pages,key="explorer_page",step=1,disabled=pages==1)
    st.caption(f"{total:,} matching records · Page {current:,} of {pages:,}")
    table(data)
    export(data, f"{name}-page-{current}.csv", "Export current page")
