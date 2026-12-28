import os
import pandas as pd
import psycopg
import streamlit as st
from psycopg.rows import dict_row

DB = os.getenv("DB_URL", "postgresql://nexus:nexus@localhost/nexus")

def load(table):
    with psycopg.connect(DB, row_factory=dict_row) as conn:
        rows = conn.execute(
            f"SELECT * FROM {table} ORDER BY time DESC LIMIT 120").fetchall()
    df = pd.DataFrame(rows)
    if not df.empty:
        df["time"] = pd.to_datetime(df["time"], utc=True).dt.tz_convert("Asia/Kolkata")
    return df

st.title("NEXUS")
from hints import current_hint

st.subheader("Root-cause hint")
st.info(current_hint())
@st.fragment(run_every=5)
def charts():
    system, bank = load("metrics"), load("app_metrics")
    if system.empty or bank.empty:
        st.write("Waiting for data...")
        return
    st.subheader("Bank: average response time (s)")
    st.line_chart(bank, x="time", y="avg_seconds")
    st.subheader("Bank: failures")
    st.line_chart(bank, x="time", y="failures")
    st.subheader("Machine: CPU and memory (%)")
    st.line_chart(system, x="time", y=["cpu", "memory"])

charts()

@st.fragment(run_every=5)
def alerts():
    st.subheader("Alerts")
    df = load("alerts")
    if df.empty:
        st.write("No alerts yet")
    else:
        st.dataframe(df, hide_index=True)

alerts()
