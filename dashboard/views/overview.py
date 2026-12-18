import plotly.express as px
import streamlit as st

import queries as q
from components import architecture, chart, latest, metrics, table, title


def show():
    title("Operations overview", "Stored measurements and the latest committed batch activity.")
    counts, runs, quality = q.counts(), q.runs(), q.quality()
    metrics([("Measurements stored", counts.historical + counts.simulated),
             ("Historical measurements", counts.historical), ("Simulated readings", counts.simulated)])
    metrics([("Simulated machines", counts.machines), ("Quarantined records", counts.rejected),
             ("Successful runs", counts.successful)])
    st.subheader("Latest execution")
    st.write(latest(runs))
    a, b = st.columns([3, 2])
    with a:
        if not quality.empty:
            fig = px.bar(quality, x="scanned", y="source", color="source", text_auto=",",
                         orientation="h", labels={"scanned":"Observations scanned", "source":""})
            fig.update_layout(showlegend=False)
            chart(fig, "Ingestion by source", left_margin=86)
        else:
            st.info("No completed ingestion batches.")
    with b:
        with st.container(border=True):
            st.subheader("Data acceptance")
            total, valid = quality.scanned.sum(), quality.valid.sum()
            if total:
                st.metric("Valid share of scans", f"{valid / total:.2%}")
                st.progress(float(valid / total))
                st.caption(f"{valid:,} valid of {total:,} inputs across successful runs, including replays.")
            else:
                st.caption("Awaiting a successful scan.")
    st.subheader("Recent pipeline activity")
    table(runs[["started_at","status","source","loaded_count","rejected_count"]].head(5))
    architecture()
