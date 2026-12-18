"""Consistent presentation for the six workspace pages."""
import json

import pandas as pd
import plotly.express as px
import streamlit as st

COLORS = ["#42d6bd", "#649dff", "#ffad68", "#a89bf6", "#66c5ed"]
LABELS = {"air_temperature_c": "Air (°C)", "process_temperature_c": "Process (°C)",
          "rotational_speed_rpm": "Speed (rpm)", "torque_nm": "Torque (Nm)",
          "tool_wear_min": "Tool wear (min)", "timestamp_utc": "Event time (UTC)",
          "product_type": "Product type", "machine_id": "Simulated machine",
          "value": "Value", "variable": "Measurement", "count": "Observations"}
px.defaults.color_discrete_sequence = COLORS
px.defaults.labels = LABELS


def styles():
    st.html("""<style>
    .stMainBlockContainer {max-width:1540px;padding-top:2.5rem}
    h1 {letter-spacing:-.04em} h2,h3 {letter-spacing:-.025em}
    [data-testid="stMetric"] {background:#122235;border:1px solid #2a4054;
       border-top:2px solid #349b96;border-radius:12px;padding:1rem;height:100%}
    [data-testid="stMetricValue"] {font-variant-numeric:tabular-nums}
    [data-testid="stSidebar"] {border-right:1px solid #273849}
    .flow {display:flex;gap:.55rem;align-items:center;flex-wrap:wrap;padding:.6rem 0}
    .flow b {color:#91eddf;background:#122c35;padding:.6rem .8rem;border:1px solid #275359;border-radius:8px}
    .flow span {color:#9cafc5}.brand {font-weight:750;font-size:1.45rem;letter-spacing:-.04em}
    .brand i {color:#42d6bd;font-style:normal}
    </style>""")


def title(name, description):
    st.title(name)
    st.caption(description)


def metrics(items):
    for col, (label, value) in zip(st.columns(len(items)), items):
        col.metric(label, value if isinstance(value, str) else f"{value:,}")


def chart(fig, title, key=None, left_margin=62):
    fig.update_layout(title=dict(text=title, x=.04, xanchor="left", font=dict(size=17)), paper_bgcolor="#101e2f",
                      plot_bgcolor="#101e2f", font=dict(color="#d4e1ec", family="Arial, sans-serif"), height=340,
                      margin=dict(l=left_margin, r=24, t=58, b=68),
                      legend=dict(orientation="h", yanchor="top", y=-.32),
                      colorway=COLORS, hoverlabel=dict(bgcolor="#203447"))
    fig.update_xaxes(gridcolor="#233548", zeroline=False, automargin=True)
    fig.update_yaxes(gridcolor="#233548", zeroline=False, automargin=True)
    st.plotly_chart(fig, width="stretch", theme=None, key=key,
                    config={"displaylogo": False, "responsive": True})


def architecture():
    st.subheader("Data architecture")
    st.html("""<div class="flow" aria-label="Batch ETL workflow">
    <b>Historical CSV<br>Simulated REST API</b><span>→</span><b>Extract &amp; archive</b>
    <span>→</span><b>Transform</b><span>→</span><b>Validate</b><span>→</span>
    <b>PostgreSQL<br>Measurements / quarantine</b><span>→</span><b>Analytics dashboard</b></div>""")


def table(df):
    st.dataframe(display_frame(df), width="stretch", hide_index=True)


def display_frame(df):
    df = df.copy()
    for name in ("run_id", "last_run_id"):
        if name in df:
            df[name] = df[name].astype("string")
    for name in ("payload", "reasons", "source_counts"):
        if name in df:
            df[name] = df[name].map(lambda x: json.dumps(x, ensure_ascii=False, default=str))
    return df


def export(df, filename, label):
    st.download_button(label, display_frame(df).to_csv(index=False).encode("utf-8-sig"),
                       filename, "text/csv", icon=":material/download:")


def latest(df):
    if df.empty:
        return "No runs recorded"
    row = df.iloc[0]
    return f"{row.status.capitalize()} · {pd.Timestamp(row.started_at).tz_convert('UTC'):%Y-%m-%d %H:%M:%S} UTC"
