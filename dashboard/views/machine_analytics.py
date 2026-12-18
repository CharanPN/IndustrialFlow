from datetime import datetime, time

import pandas as pd
import plotly.express as px
import streamlit as st

import queries as q
from components import LABELS, chart, table, title


def historical():
    df = q.records("historical_measurements")
    st.caption("AI4I product observations have no physical machine IDs or event timestamps.")
    a, b = st.columns(2)
    types = sorted(df.product_type.unique())
    selected = a.multiselect("Product types", types, default=types)
    status = b.selectbox("Failure status", ["All observations", "Failed", "No failure"])
    df = df[df.product_type.isin(selected)]
    if status != "All observations":
        df = df[df.machine_failure == int(status == "Failed")]
    if df.empty:
        st.info("No historical observations match these filters.")
        return
    st.caption(f"{len(df):,} matching historical observations. Rates use the filtered observations as denominator.")
    rate = df.groupby("product_type", as_index=False).machine_failure.mean()
    rate["Failure rate (%)"] = 100 * rate.machine_failure
    left, right = st.columns(2)
    with left:
        chart(px.bar(rate, x="product_type", y="Failure rate (%)", color="product_type"), "Failure rate by product type")
        chart(px.scatter(df, x="rotational_speed_rpm", y="torque_nm", color="product_type",
                         opacity=.45, hover_data=["udi"], render_mode="webgl"), "Rotational speed vs torque")
    with right:
        temps = df[q.METRICS[:2]].rename(columns=LABELS).melt(var_name="Sensor", value_name="Temperature (°C)")
        chart(px.histogram(temps, x="Temperature (°C)", color="Sensor", barmode="overlay", opacity=.7),
              "Temperature distributions")
        chart(px.histogram(df, x="tool_wear_min", nbins=35), "Tool wear distribution")
    modes = df[q.MODES].sum().rename_axis("Mode").reset_index(name="Flagged observations")
    modes["Mode"] = ["Tool wear", "Heat dissipation", "Power", "Overstrain", "Random"]
    chart(px.bar(modes, x="Mode", y="Flagged observations"), "Failure modes")


def simulated():
    df = q.records("sensor_readings")
    if df.empty:
        st.info("No simulated readings stored.")
        return
    df["timestamp_utc"] = pd.to_datetime(df.timestamp_utc, utc=True)
    a, b = st.columns(2)
    machines = sorted(df.machine_id.unique())
    selected = a.multiselect("Simulated machines", machines, default=machines)
    lo, hi = df.timestamp_utc.min().date(), df.timestamp_utc.max().date()
    dates = b.date_input("Event date range (UTC)", (lo, hi), min_value=lo, max_value=hi)
    if len(dates) != 2:
        st.info("Select both ends of the UTC date range.")
        return
    with st.expander("Refine time range"):
        a, b = st.columns(2)
        start = a.time_input("From time (UTC)", time.min, step=60)
        end = b.time_input("Through minute (UTC)", time(23, 59), step=60)
    lower = pd.Timestamp(datetime.combine(dates[0], start), tz="UTC")
    upper = pd.Timestamp(datetime.combine(dates[1], end), tz="UTC") + pd.Timedelta(minutes=1)
    df = df[df.machine_id.isin(selected) & (df.timestamp_utc >= lower) &
            (df.timestamp_utc < upper)].sort_values("timestamp_utc")
    if df.empty:
        st.info("No simulated readings match these filters.")
        return
    temps = df.melt(id_vars=["timestamp_utc","machine_id"], value_vars=q.METRICS[:2],
                    var_name="Sensor", value_name="Temperature (°C)")
    temps["Sensor"] = temps.Sensor.map(LABELS)
    fig = px.line(temps, x="timestamp_utc", y="Temperature (°C)", color="machine_id", line_dash="Sensor", markers=True)
    fig.update_layout(legend_title_text="")
    fig.add_hline(y=80, line_dash="dot", line_color="#ffad68", annotation_text="Process threshold · 80 °C")
    chart(fig, "Simulated temperatures")
    for col, name in zip(st.columns(3), q.METRICS[2:]):
        with col:
            chart(px.line(df, x="timestamp_utc", y=name, color="machine_id", markers=True), LABELS[name])
    st.subheader("Hourly averages")
    hourly = df.assign(hour_utc=df.timestamp_utc.dt.floor("h")).groupby(["machine_id","hour_utc"])
    table(hourly[q.METRICS].mean().join(hourly.size().rename("readings")).reset_index())
    st.subheader("Abnormal readings")
    st.caption("Simulated process temperature above 80 °C.")
    hot = df[df.process_temperature_c > 80]
    if hot.empty:
        st.info("No readings exceed the threshold.")
    else:
        table(hot)


def show():
    title("Machine analytics", "Explore product-level history and simulated equipment telemetry.")
    a, b = st.tabs(["Historical · AI4I", "Simulated · Sensor API"])
    with a:
        historical()
    with b:
        simulated()
