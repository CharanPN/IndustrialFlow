import pandas as pd
import plotly.express as px
import streamlit as st

import queries as q
from components import chart, latest, metrics, table, title


def show():
    title("Pipeline monitoring", "Execution history, committed row counts and the simulated ingestion cursor.")
    runs = q.runs()
    metrics([("Total runs",len(runs)), ("Successful",int((runs.status=="success").sum())),
             ("Failed",int((runs.status=="failed").sum()))])
    st.subheader("Latest execution")
    st.write(latest(runs))
    if not runs.empty:
        df = runs.sort_values("started_at").copy()
        df["Run"] = df.started_at.dt.strftime("%m-%d %H:%M:%S") + " · " + df.run_id.str[:6]
        names = {"historical":"Historical scanned", "simulated":"Simulated fetched",
                 "loaded_count":"Measurements inserted", "rejected_count":"Quarantined"}
        fig = px.bar(df.rename(columns=names), x="Run", y=list(names.values()), barmode="group",
                     labels={"value":"Records","variable":"Metric"})
        chart(fig, "Volume per execution")
        completed = df.dropna(subset=["seconds"])
        if not completed.empty:
            chart(px.bar(completed, x="Run", y="seconds", color="status",
                         labels={"seconds":"Seconds","status":"Status"}), "Execution duration")
        st.subheader("Execution history")
        table(runs.rename(columns=names))
    st.subheader("Incremental checkpoint")
    checkpoints = q.records("ingestion_checkpoints")
    if checkpoints.empty:
        st.info("No committed checkpoint.")
    else:
        table(checkpoints)
        st.caption("The next simulated request starts after the last durably handled reading ID. The cursor commits with accepted and quarantined records.")
    successful = runs[runs.status=="success"]
    if not successful.empty:
        row = successful.iloc[0]
        scanned = int(pd.Series([row.historical,row.simulated]).sum())
        st.write(f"Latest successful batch scanned **{scanned:,}** inputs and inserted **{row.loaded_count:,}** measurements. "
                 "Existing measurement keys are skipped on replay. An empty simulated page leaves the checkpoint unchanged.")
