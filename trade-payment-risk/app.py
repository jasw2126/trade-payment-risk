"""Streamlit dashboard: streamlit run app.py"""
import subprocess, sys
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parent
TEAL = "#0F5C6E"
st.set_page_config(page_title="Trade payment risk", layout="wide")

@st.cache_data(show_spinner="Preparing synthetic data (first run only)...")
def load():
    clean, scores = ROOT/"data/processed/payments_clean.csv", ROOT/"data/processed/anomaly_scores.csv"
    if not (clean.exists() and scores.exists()):
        for d in ("data/processed", "reports/figures"):
            (ROOT/d).mkdir(parents=True, exist_ok=True)
        for script in ("01_generate_data.py", "03_clean_eda.py", "05_anomaly.py"):
            subprocess.run([sys.executable, str(ROOT/"src"/script)], check=True)
    p = pd.read_csv(clean, parse_dates=["initiated_at"]).merge(pd.read_csv(scores), on="payment_id")
    p = p.merge(pd.read_csv(ROOT/"data/raw/customers.csv")[["customer_id","industry"]], on="customer_id")
    names = pd.read_csv(ROOT/"data/raw/countries.csv").set_index("country_code").country_name
    p["country"] = p.destination_country.map(names)
    p["failed"] = p.status.eq("Failed").astype(int)
    p["completed"] = 1 - p.failed
    return p

def rates(df, col):
    g = df.groupby(col).agg(payments=("payment_id","size"), failed=("failed","sum"),
                            delayed=("delayed","sum"), completed=("completed","sum")).reset_index()
    g["Failure rate %"] = (100*g.failed/g.payments).round(2)
    g["Delay rate %"] = (100*g.delayed/g.completed.where(g.completed > 0)).round(2)
    return g

def bar(df, col, metric, title):
    g = rates(df, col).sort_values(metric)
    fig = px.bar(g, x=metric, y=col, orientation="h", title=title, hover_data=["payments"],
                 color_discrete_sequence=[TEAL])
    fig.update_layout(yaxis_title=None, height=max(320, 30*len(g)+100))
    fig.update_yaxes(type="category")
    st.plotly_chart(fig)

data = load()
st.title("Trade finance and payment risk")
st.caption("Synthetic data with fictitious banks and companies. Patterns reflect how the data was generated, "
           "not real banking behaviour.")

df = data
with st.sidebar:
    st.header("Filters")
    start, end = data.initiated_at.min().date(), data.initiated_at.max().date()
    picked = st.date_input("Initiated between", (start, end), min_value=start, max_value=end)
    if len(picked) == 2:
        df = df[df.initiated_at.dt.date.between(*picked)]
    for label, col in [("Destination","country"), ("Industry","industry"), ("Payment type","payment_type")]:
        choice = st.multiselect(label, sorted(data[col].unique()))
        if choice:
            df = df[df[col].isin(choice)]

if df.empty:
    st.info("No payments match these filters. Widen the date range or remove a filter.")
    st.stop()

k = st.columns(5)
k[0].metric("Payments", f"{len(df):,}")
k[1].metric("Value (USD)", f"{df.amount_usd.sum()/1e9:.2f} bn")
k[2].metric("Failure rate", f"{df.failed.mean():.2%}")
k[3].metric("Delay rate", f"{df.delayed.sum()/df.completed.sum():.2%}" if df.completed.sum() else "n/a")
k[4].metric("Straight-through", f"{df.stp_flag.mean():.1%}")

overview, risk, eff, anom = st.tabs(["Overview", "Country and industry risk", "Efficiency", "Anomalies"])

with overview:
    m = df.groupby(df.initiated_at.dt.strftime("%Y-%m")).amount_usd.sum().reset_index()
    fig = px.line(m, x="initiated_at", y="amount_usd", markers=True, title="Monthly payment value (USD)",
                  color_discrete_sequence=[TEAL])
    fig.update_layout(xaxis_title=None, yaxis_title=None)
    st.plotly_chart(fig)
    fails = df[df.failed == 1].failure_reason.value_counts().sort_values().reset_index()
    if len(fails):
        fig = px.bar(fails, x="count", y="failure_reason", orientation="h", title="Why payments fail",
                     color_discrete_sequence=[TEAL])
        fig.update_layout(yaxis_title=None)
        st.plotly_chart(fig)

with risk:
    metric = st.radio("Measure", ["Delay rate %", "Failure rate %"], horizontal=True)
    st.caption("Small filtered groups give unstable rates. Hover to see the payment count.")
    left, right = st.columns(2)
    with left: bar(df, "country", metric, "By destination")
    with right: bar(df, "industry", metric, "By industry")

with eff:
    metric = st.radio("Measure ", ["Delay rate %", "Failure rate %"], horizontal=True)
    left, right = st.columns(2)
    with left:
        bar(df, "intermediary_count", metric, "By number of intermediary banks")
        bar(df.assign(route=df.stp_flag.map({1:"Straight-through", 0:"Manual handling"})), "route", metric, "By processing route")
    with right:
        bar(df, "payment_type", metric, "By payment type")
        day = df.initiated_at.dt.dayofweek.ge(5).map({True:"Weekend", False:"Weekday"})
        bar(df.assign(day=day), "day", metric, "Weekday and weekend")

with anom:
    flagged = df[df.is_flagged == 1].sort_values("anomaly_score", ascending=False)
    st.write(f"{len(flagged):,} payments flagged for human review. A flag is not proof of fraud.")
    cols = ["payment_id","customer_id","country","payment_type","amount_usd","initiated_at","anomaly_score"]
    st.dataframe(flagged[cols], hide_index=True)
    st.download_button("Download alerts (CSV)", flagged[cols].to_csv(index=False), "alerts.csv", "text/csv")
