"""Streamlit dashboard: streamlit run app.py"""
import subprocess, sys
from pathlib import Path
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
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

NAVY, BLUE, CYAN, RED, GREY = "#051C2C", "#2251FF", "#00A9F4", "#D64550", "#B8C2CC"
SCALE = [[0,"#2E9E73"],[0.5,"#F2B134"],[1,RED]]
POS = {"US":(38,-97),"GB":(54,-2),"DE":(51,10),"SG":(1.3,104),"JP":(36,138),"IN":(22,79),"CN":(35,104),"AE":(24,54),
       "HK":(22.3,114),"BR":(-10,-53),"MX":(23,-102),"ZA":(-29,24),"ID":(-2,118),"TR":(39,35),"NG":(9,8)}
st.markdown("""<style>
.block-container{padding-top:3rem;max-width:1400px}
.hero{background:linear-gradient(110deg,#051C2C 55%,#123A8C);color:#fff;padding:26px 30px;border-bottom:4px solid #00A9F4}
.hero h1{font-family:Georgia,serif;font-size:2rem;color:#fff;margin:0;padding:0}
.hero p{margin:6px 0 0;color:#C9D6E3}
h3{font-family:Georgia,serif;color:#051C2C}
[data-testid="stMetric"]{background:#fff;border-top:3px solid #051C2C}
</style>""", unsafe_allow_html=True)

def summarise(d, col):
    g = d.groupby(col).agg(payments=("payment_id","size"), value=("amount_usd","sum"), failed=("failed","sum"),
                           delayed=("delayed","sum"), done=("completed","sum")).reset_index()
    g["breach"] = 100*g.delayed/g.done.where(g.done > 0)
    g["failure"] = 100*g.failed/g.payments
    return g

def breach(d):
    return 100*d.delayed.sum()/d.completed.sum() if d.completed.sum() else 0

def show(fig, height=430, **kw):
    fig.update_layout(height=height, margin=dict(l=0, r=0, t=30, b=0), paper_bgcolor="rgba(0,0,0,0)",
                      font=dict(color=NAVY), legend_title_text="")
    return st.plotly_chart(fig, **kw)

data = load()
by = data.groupby("customer_id")
data["times_usual"] = data.amount_usd / by.amount_usd.transform("median")
data["hour"] = data.initiated_at.dt.hour
data["dest_share"] = (data.groupby(["customer_id","destination_country"]).payment_id.transform("size")
                      / by.payment_id.transform("size"))

with st.sidebar:
    st.header("Filters")
    years = st.multiselect("Year", [2025, 2026])
    picks = {c: st.multiselect(l, sorted(data[c].unique())) for l, c in
             [("Destination","country"),("Industry","industry"),("Payment type","payment_type"),("Channel","channel")]}
    st.caption("Synthetic data. Not real banks, customers or country assessments.")
df = data[data.initiated_at.dt.year.isin(years)] if years else data
for c, v in picks.items():
    if v:
        df = df[df[c].isin(v)]
if df.empty:
    st.info("No payments match. Remove a filter.")
    st.stop()

late = df[(df.failed == 1) | (df.delayed == 1)]
st.markdown(f"""<div class="hero"><h1>${late.amount_usd.sum()/1e9:.2f} bn of ${df.amount_usd.sum()/1e9:.2f} bn
in payments failed or arrived late</h1><p>Global trade payments: performance, risk and improvement priorities.
Synthetic data for demonstration.</p></div>""", unsafe_allow_html=True)

monthly = summarise(df.assign(month=df.initiated_at.dt.strftime("%Y-%m")), "month")
cards = [("Payments", f"{len(df):,}", monthly.payments), ("Value", f"${df.amount_usd.sum()/1e9:.2f} bn", monthly.value),
         ("SLA breach rate", f"{breach(df):.2f}%", monthly.breach), ("Failure rate", f"{100*df.failed.mean():.2f}%", monthly.failure),
         ("Anomaly alerts", f"{int(df.is_flagged.sum()):,}", None)]
for col, (label, value, trend) in zip(st.columns(5), cards):
    col.metric(label, value, chart_data=None if trend is None else trend.fillna(0).tolist(), border=True)

page = st.radio("View", ["Executive briefing","3D global flows","3D risk lab","What-if simulator","Investigations"],
                horizontal=True, label_visibility="collapsed")

if page == "Executive briefing":
    reasons = df[df.failed == 1].failure_reason.value_counts()
    manual, auto = df[df.stp_flag == 0], df[df.stp_flag == 1]
    a, b = st.columns([3, 2])
    with a:
        st.subheader(f"Manual handling: {breach(manual):.0f}% breach SLA, straight-through: {breach(auto):.0f}%")
        flow = df.assign(route=df.stp_flag.map({1:"Straight-through",0:"Manual"}),
                         outcome="On time").copy()
        flow.loc[flow.delayed == 1, "outcome"] = "Late"
        flow.loc[flow.failed == 1, "outcome"] = "Failed"
        show(px.parallel_categories(flow, dimensions=["payment_type","route","outcome"], color=flow.failed + flow.delayed,
             color_continuous_scale=[BLUE, RED], labels=dict(payment_type="Payment type", route="Route", outcome="Outcome"))
             .update_layout(coloraxis_showscale=False).update_traces(line_shape="hspline"))
    with b:
        st.subheader(f"{reasons.index[0]} leads failures" if len(reasons) else "No failures in this selection")
        if len(reasons):
            show(px.sunburst(df[df.failed == 1], path=["failure_reason","payment_type"], color_discrete_sequence=[NAVY,BLUE,CYAN,GREY]))
    g = summarise(df, "country")
    st.subheader("Where to act first: click a bubble to drill down")
    fig = px.scatter(g, x="failure", y="breach", size="value", color="breach", text="country", custom_data=["country"],
                     color_continuous_scale=SCALE, size_max=55, labels=dict(failure="Failure rate %", breach="SLA breach %"))
    fig.add_vline(x=100*df.failed.mean(), line_dash="dot")
    fig.add_hline(y=breach(df), line_dash="dot")
    fig.update_traces(textposition="top center")
    event = show(fig, 500, on_select="rerun", selection_mode="points", key="bubble")
    if event and event.selection.points:
        name = event.selection.points[0]["customdata"][0]
        d = df[df.country == name]
        st.markdown(f"**{name}:** {len(d):,} payments, ${d.amount_usd.sum()/1e6:,.0f} m, {breach(d):.1f}% breaches")
        x, y = st.columns(2)
        for col, key, title in [(x,"industry","SLA breach % by industry"), (y,"payment_type","SLA breach % by payment type")]:
            with col:
                st.write(title)
                show(px.bar(summarise(d, key).sort_values("breach"), x="breach", y=key, orientation="h",
                            hover_data=["payments"], color_discrete_sequence=[BLUE]).update_layout(yaxis_title=None), 320)

elif page == "3D global flows":
    st.subheader("Payment corridors on a rotating globe")
    n = st.slider("Corridors shown (largest by value)", 10, 80, 30)
    c = summarise(df, ["origin_country","destination_country"]).nlargest(n, "value")
    fig = go.Figure()
    for r in c.itertuples():
        (la1, lo1), (la2, lo2) = POS[r.origin_country], POS[r.destination_country]
        colour = RED if r.breach > 18 else "#F2B134" if r.breach > 12 else "#2EE59D"
        fig.add_trace(go.Scattergeo(lat=[la1,la2], lon=[lo1,lo2], mode="lines", line=dict(color=colour, width=1+5*r.value/c.value.max()),
            hoverinfo="text", text=f"{r.origin_country} to {r.destination_country}: ${r.value/1e6:,.0f} m, {r.breach:.1f}% breach",
            showlegend=False))
    fig.add_trace(go.Scattergeo(lat=[v[0] for v in POS.values()], lon=[v[1] for v in POS.values()], text=list(POS),
        mode="markers+text", textposition="top center", textfont=dict(color="white"),
        marker=dict(size=8, color=CYAN), showlegend=False))
    fig.update_geos(projection_type="orthographic", projection_rotation=dict(lon=70, lat=20), showland=True,
                    landcolor="#16385C", showocean=True, oceancolor=NAVY, showcountries=True, countrycolor="#3C5F85",
                    bgcolor="rgba(0,0,0,0)")
    fig.frames = [go.Frame(layout=dict(geo=dict(projection=dict(rotation=dict(lon=(70+a) % 360, lat=20))))) for a in range(0,361,6)]
    fig.update_layout(updatemenus=[dict(type="buttons", x=0, y=1, buttons=[
        dict(label="Rotate", method="animate", args=[None, dict(frame=dict(duration=80, redraw=True), fromcurrent=True)]),
        dict(label="Pause", method="animate", args=[[None], dict(mode="immediate", frame=dict(duration=0))])])])
    show(fig, 680)
    st.caption("Drag to spin. Green: breach up to 12%. Amber: 12 to 18%. Red: above 18%.")

elif page == "3D risk lab":
    a, b = st.columns(2)
    with a:
        st.subheader("Destination risk in three dimensions")
        g = summarise(df, "country")
        show(px.scatter_3d(g, x="failure", y="breach", z="value", size="payments", color="breach", text="country",
             color_continuous_scale=SCALE, size_max=40, labels=dict(failure="Failure %", breach="Breach %", value="Value USD")), 560)
    with b:
        st.subheader("Delay builds with time of day and intermediaries")
        done = df[df.completed == 1]
        grid = done.pivot_table(index="intermediary_count", columns="hour", values="delayed", aggfunc="mean")*100
        size = done.pivot_table(index="intermediary_count", columns="hour", values="delayed", aggfunc="size")
        grid = grid.where(size >= 20)
        fig = go.Figure(go.Surface(x=grid.columns, y=grid.index, z=grid.values, colorscale=SCALE))
        fig.update_layout(scene=dict(xaxis_title="Hour", yaxis_title="Intermediaries", zaxis_title="Breach %"))
        show(fig, 560)
        st.caption("Cells with under 20 payments are left blank. Drag to rotate, scroll to zoom.")

elif page == "What-if simulator":
    st.subheader("How many late payments could process improvement avoid?")
    a, b = st.columns(2)
    fix = a.slider("Share of manual payments moved to straight-through (%)", 0, 100, 30)
    early = b.slider("Share of after-16:00 payments moved before cut-off (%)", 0, 100, 30)
    done = df[df.completed == 1]
    def saving(flag, share):
        bad, good = done[flag], done[~flag]
        if bad.empty or good.empty:
            return 0.0
        return max(bad.delayed.mean() - good.delayed.mean(), 0)*len(bad)*share/100
    s1, s2 = saving(done.stp_flag == 0, fix), saving(done.hour >= 16, early)
    now = done.delayed.sum()
    fig = go.Figure(go.Waterfall(x=["Late today","Straight-through","Earlier cut-off","Estimated late"],
        measure=["absolute","relative","relative","total"], y=[now, -s1, -s2, 0],
        text=[f"{v:,.0f}" for v in [now, -s1, -s2, now-s1-s2]], textposition="outside",
        decreasing=dict(marker_color="#2E9E73"), totals=dict(marker_color=BLUE), increasing=dict(marker_color=NAVY)))
    show(fig, 480)
    st.info(f"Estimated reduction: {s1+s2:,.0f} late payments ({(s1+s2)/max(now,1):.1%}). Directional only: it uses observed "
            "differences, not proven causes, and the two effects can overlap.")

else:
    st.subheader("Anomaly space: drag to explore the alerts")
    top = st.slider("Minimum anomaly score", float(data.anomaly_score.min()), float(data.anomaly_score.max()),
                    float(data[data.is_flagged == 1].anomaly_score.min()))
    q = df[(df.is_flagged == 1) & (df.anomaly_score >= top)].sort_values("anomaly_score", ascending=False)
    sample = pd.concat([df[df.is_flagged == 0].sample(min(2500, int((df.is_flagged == 0).sum())), random_state=1), q])
    sample = sample.assign(group=sample.payment_id.isin(q.payment_id).map({True:"Alert", False:"Other"}))
    fig = px.scatter_3d(sample, x="hour", y="dest_share", z="times_usual", color="group", log_z=True, opacity=0.7,
        hover_name="payment_id", hover_data=["amount_usd","country"], color_discrete_map={"Alert":RED,"Other":GREY},
        labels=dict(hour="Hour", dest_share="Destination familiarity", times_usual="x usual amount"))
    fig.update_traces(marker_size=3)
    show(fig, 600)
    st.caption("Shows all selected alerts and a sample of other payments. An alert is not proof of fraud.")
    cols = ["payment_id","customer_id","country","amount_usd","initiated_at","times_usual","anomaly_score"]
    st.write(f"{len(q):,} alerts. Select a row to see the customer's history.")
    ev = st.dataframe(q[cols], hide_index=True, on_select="rerun", selection_mode="single-row", key="queue")
    st.download_button("Download alerts (CSV)", q[cols].to_csv(index=False), "alerts.csv", "text/csv")
    if ev and ev.selection.rows:
        cust = q.iloc[ev.selection.rows[0]].customer_id
        h = data[data.customer_id == cust]
        show(px.scatter(h, x="initiated_at", y="amount_usd", color=h.is_flagged.astype(bool), log_y=True,
             color_discrete_map={True:RED, False:BLUE}, title=f"{cust}: payment history, alerts in red")
             .update_layout(showlegend=False))
