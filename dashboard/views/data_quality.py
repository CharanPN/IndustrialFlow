import plotly.express as px
import streamlit as st

import queries as q
from components import COLORS, chart, display_frame, export, metrics, table, title


def show():
    title("Data quality", "Validation outcomes across committed batches and the records held in quarantine.")
    quality = q.quality()
    total, valid, rejected = (int(quality[k].sum()) for k in ("scanned","valid","rejected"))
    metrics([("Processed scans",total), ("Valid scans",valid), ("Rejected scans",rejected)])
    st.caption("Denominator: all inputs scanned in successful runs. Replayed historical rows count again; storage counts use unique measurement keys.")
    metrics([("Acceptance rate",f"{valid/total:.2%}" if total else "—"),
             ("Rejection rate",f"{rejected/total:.2%}" if total else "—")])
    rows = q.records("rejected_records")
    a,b = st.columns(2)
    if total:
        with a:
            donut = px.pie(names=["Valid","Rejected"], values=[valid,rejected], hole=.7,
                           color_discrete_sequence=[COLORS[0],COLORS[2]])
            donut.update_traces(textinfo="none", hovertemplate="%{label}: %{value:,} scans<extra></extra>")
            donut.add_annotation(text=f"{valid/total:.2%}<br>accepted", showarrow=False, font_size=18)
            chart(donut, "Scan outcomes")
        with b:
            chart(px.bar(quality,x="source",y="rejected", color="source"), "Rejections by source")
    if rows.empty:
        st.info("The quarantine is empty.")
        return
    rules = rows.reasons.explode().value_counts().rename_axis("Validation rule").reset_index(name="Records")
    rules["Validation rule"] = rules["Validation rule"].str.replace("_", " ").str.replace(":", " · ")
    chart(px.bar(rules.sort_values("Records"), y="Validation rule", x="Records", orientation="h"),
          "Records by validation rule", left_margin=205)
    st.subheader("Quarantined records")
    st.caption("A record can trigger several rules. Search includes payloads and reason codes.")
    query = st.text_input("Search quarantine", placeholder="Reading ID, source, field or reason…")
    if query:
        text = display_frame(rows).astype(str).agg(" ".join, axis=1)
        rows = rows[text.str.contains(query, case=False, regex=False)]
    table(rows[["rejection_id","created_at","source","reasons"]])
    export(rows, "industrialflow-rejections.csv", f"Export {len(rows):,} filtered records")
    if not rows.empty:
        with st.expander("Inspect raw record"):
            key = st.selectbox("Rejection ID", rows.rejection_id.tolist())
            row = rows[rows.rejection_id == key].iloc[0]
            st.write(" · ".join(row.reasons))
            st.json(row.payload)
