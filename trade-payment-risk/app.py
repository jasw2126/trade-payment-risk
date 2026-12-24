"""Streamlit dashboard: streamlit run app.py"""
import subprocess, sys
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parent
TEAL = "#0F5C6E"
st.set_page_config(page_title="Payment Risk Control Centre", layout="wide")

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

def kpis(d):
    n, done = len(d), d.completed.sum()
    return {"n": n, "value": d.amount_usd.sum(), "fail": 100*d.failed.mean() if n else 0,
            "delay": 100*d.delayed.sum()/done if done else 0, "stp": 100*d.stp_flag.mean() if n else 0,
            "risk_value": d.loc[(d.failed == 1) | (d.delayed == 1), "amount_usd"].sum()}

def scorecard(d, col, base):
    g = d.groupby(col).agg(payments=("payment_id","size"), value=("amount_usd","sum"), failed=("failed","sum"),
                           delayed=("delayed","sum"), completed=("completed","sum"), alerts=("is_flagged","sum"))
    g["Failure %"] = 100*g.failed/g.payments
    g["Delay %"] = 100*g.delayed/g.completed.where(g.completed > 0)
    g["Risk index"] = 0.5*g["Failure %"]/max(base["fail"], 0.01) + 0.5*g["Delay %"]/max(base["delay"], 0.01)
    g["Rating"] = "Normal"
    g.loc[g["Risk index"] > 1.0, "Rating"] = "Watch"
    g.loc[g["Risk index"] > 1.25, "Rating"] = "High"
    g.loc[g.payments < 100, "Rating"] = "Low volume"
    g["Value (USD m)"] = g.value/1e6
    return g.sort_values("Risk index", ascending=False).reset_index()

def table(g, col, label):
    colours = {"High":"#F8D7DA", "Watch":"#FFF1CC", "Normal":"#DCEFE3"}
    view = g[[col,"Rating","Risk index","payments","Value (USD m)","Failure %","Delay %","alerts"]]
    view = view.rename(columns={col:label, "payments":"Payments", "alerts":"Alerts"})
    st.dataframe(view.style.map(lambda v: f"background-color: {colours.get(v,'')}", subset=["Rating"])
                 .format({"Risk index":"{:.2f}","Value (USD m)":"{:,.1f}","Failure %":"{:.2f}","Delay %":"{:.2f}"}),
                 hide_index=True)

def show(fig, height=360):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=45, b=10), legend_title_text="")
    st.plotly_chart(fig)

data = load().sort_values(["customer_id","initiated_at"]).reset_index(drop=True)
by_cust = data.groupby("customer_id")
data["times_usual"] = data.amount_usd / by_cust.amount_usd.transform("median")
data["dest_share"] = (data.groupby(["customer_id","destination_country"]).payment_id.transform("size")
                      / by_cust.payment_id.transform("size"))

with st.sidebar:
    st.header("Payment Risk Control Centre")
    period = st.radio("Period", ["Last 3 months","Last 6 months","Last 12 months","All data"], index=1)
    filters = {col: st.multiselect(label, sorted(data[col].unique())) for label, col in
               [("Destination","country"), ("Origin","origin_country"), ("Industry","industry"),
                ("Payment type","payment_type"), ("Channel","channel")]}
    st.caption("Synthetic data. Not real banks, customers or country assessments.")

scope = data
for col, choice in filters.items():
    if choice:
        scope = scope[scope[col].isin(choice)]
last = data.initiated_at.max().normalize() + pd.Timedelta(days=1)
months = {"Last 3 months":3, "Last 6 months":6, "Last 12 months":12}.get(period)
if months:
    start = last - pd.DateOffset(months=months)
    df = scope[scope.initiated_at >= start]
    prior = scope[(scope.initiated_at < start) & (scope.initiated_at >= start - pd.DateOffset(months=months))]
else:
    df, prior = scope, scope.iloc[0:0]
if df.empty:
    st.info("No payments match. Remove a filter or choose a longer period.")
    st.stop()

now, was = kpis(df), kpis(prior)
full = months in (3, 6) and len(prior) > 0      # 12 months has no complete prior year
st.title("Global payment operations and risk")
st.caption(f"{df.initiated_at.min():%d %b %Y} to {df.initiated_at.max():%d %b %Y}. "
           + ("Changes compare with the preceding period of the same length." if full else "No complete prior period to compare."))

def delta(key, fmt):
    return fmt.format(now[key]-was[key]) if full else None
cards = [("Payments", f"{now['n']:,}", f"{now['n']-was['n']:+,}" if full else None, "off"),
         ("Value", f"${now['value']/1e9:.2f} bn", f"{100*(now['value']/was['value']-1):+.1f}%" if full else None, "off"),
         ("Failure rate", f"{now['fail']:.2f}%", delta("fail","{:+.2f} pts"), "inverse"),
         ("SLA breach rate", f"{now['delay']:.2f}%", delta("delay","{:+.2f} pts"), "inverse"),
         ("Straight-through", f"{now['stp']:.1f}%", delta("stp","{:+.1f} pts"), "normal"),
         ("Value failed or late", f"${now['risk_value']/1e6:,.0f} m",
          f"{100*(now['risk_value']/was['risk_value']-1):+.1f}%" if full and was["risk_value"] else None, "inverse")]
for i, (col, (label, value, change, colour)) in enumerate(zip(st.columns(3) + st.columns(3), cards)):
    col.metric(label, value, change, delta_color=colour, border=True)

t1, t2, t3, t4 = st.tabs(["Executive summary", "Country and industry risk", "Operations", "Investigation queue"])
countries = scorecard(df, "country", now)

with t1:
    st.subheader("Priority actions")
    ranked = countries[countries.payments >= 100]
    if len(ranked):
        r = ranked.iloc[0]
        st.warning(f"**{r.country}** has the highest risk index ({r['Risk index']:.2f}): {r['Delay %']:.1f}% SLA breaches, "
                   f"{r['Failure %']:.1f}% failures. Review its routing and quoted timelines.")
    manual, auto = df[df.stp_flag == 0], df[df.stp_flag == 1]
    if len(manual) and len(auto):
        st.warning(f"**Manual handling:** {kpis(manual)['delay']:.1f}% breach SLA against {kpis(auto)['delay']:.1f}% "
                   "straight-through. Tighten data validation at payment entry.")
    reasons = df[df.failed == 1].failure_reason.value_counts()
    if len(reasons):
        st.warning(f"**Top failure reason:** {reasons.index[0]} ({reasons.iloc[0]/reasons.sum():.0%} of failures).")
    m = scope.assign(month=scope.initiated_at.dt.strftime("%Y-%m")).groupby("month").agg(
        value=("amount_usd","sum"), failed=("failed","sum"), delayed=("delayed","sum"),
        done=("completed","sum"), n=("payment_id","size")).reset_index()
    m["SLA breach %"], m["Failure %"] = 100*m.delayed/m.done, 100*m.failed/m.n
    a, b = st.columns(2)
    with a: show(px.bar(m, x="month", y="value", title="Monthly value (USD), all months", color_discrete_sequence=[TEAL]))
    with b: show(px.line(m, x="month", y=["SLA breach %","Failure %"], title="Service quality trend", markers=True))

with t2:
    iso = dict(US="USA",GB="GBR",DE="DEU",SG="SGP",JP="JPN",IN="IND",CN="CHN",AE="ARE",HK="HKG",BR="BRA",
               MX="MEX",ZA="ZAF",ID="IDN",TR="TUR",NG="NGA")
    geo = scorecard(df.assign(iso=df.destination_country.map(iso)), "iso", now)
    show(px.choropleth(geo, locations="iso", color="Risk index", color_continuous_scale="RdYlGn_r",
                       range_color=(0.5, 2), title="Destination risk index (1.0 = average of current selection)"), 420)
    st.caption("Index: half failure rate, half SLA breach rate, each relative to average. High above 1.25, "
               "Watch above 1.0. Under 100 payments is not rated.")
    table(countries, "country", "Destination")
    st.subheader("Industries")
    table(scorecard(df, "industry", now), "industry", "Industry")

with t3:
    done = df[df.completed == 1]
    heat = done.pivot_table(index="origin_country", columns="destination_country", values="delayed", aggfunc="mean")*100
    count = done.pivot_table(index="origin_country", columns="destination_country", values="delayed", aggfunc="size")
    show(px.imshow(heat.where(count >= 30).dropna(how="all"), color_continuous_scale="Reds", aspect="auto",
                   title="Corridor SLA breach % (30+ completed payments)", labels=dict(color="Breach %")), 480)
    a, b = st.columns(2)
    hops = scorecard(df, "intermediary_count", now).sort_values("intermediary_count")
    with a: show(px.bar(hops, x="intermediary_count", y="Delay %", title="SLA breach % by intermediary banks",
                        hover_data=["payments"], color_discrete_sequence=[TEAL]))
    with b:
        if len(reasons):
            show(px.treemap(reasons.reset_index(), path=["failure_reason"], values="count", title="Failure reasons"))
    hrs = done.groupby("payment_type").processing_hours.quantile([0.5, 0.9]).unstack()
    hrs.columns = ["Median hours","90th percentile hours"]
    st.dataframe(hrs.join(done.groupby("payment_type").sla_hours.first().rename("SLA hours")).round(1))

with t4:
    q = df[df.is_flagged == 1].sort_values("anomaly_score", ascending=False).copy()
    def why(r):
        out = []
        if r.times_usual >= 4: out.append(f"{r.times_usual:.0f}x usual amount")
        if r.initiated_at.hour < 5: out.append("night-time")
        if r.dest_share < 0.02: out.append("rare destination")
        return ", ".join(out) or "unusual combination"
    st.write(f"{len(q):,} alerts worth ${q.amount_usd.sum()/1e6:,.1f} m. An alert needs human review and is not proof of fraud.")
    if len(q):
        q["Indicators"] = q.apply(why, axis=1)
        cols = ["payment_id","customer_id","country","payment_type","amount_usd","initiated_at","Indicators","anomaly_score"]
        st.dataframe(q[cols], hide_index=True, column_config={
            "amount_usd": st.column_config.NumberColumn("Amount (USD)", format="dollar"),
            "anomaly_score": st.column_config.ProgressColumn("Score", min_value=0, max_value=1, format="%.2f")})
        st.download_button("Download alerts (CSV)", q[cols].to_csv(index=False), "alerts.csv", "text/csv")
        pick = st.selectbox("Investigate a payment", q.payment_id)
        row = q[q.payment_id == pick].iloc[0]
        st.write(f"**{row.customer_id}**, {row.industry}. Indicators: {row.Indicators}.")
        st.caption("Latest 15 payments by this customer, all periods")
        st.dataframe(data[data.customer_id == row.customer_id].nlargest(15, "initiated_at")[
            ["payment_id","initiated_at","country","amount_usd","status","is_flagged"]], hide_index=True)
