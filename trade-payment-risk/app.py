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

BG, INK, DIM, LINE, HOT = "#0B0B0C", "#ECEAE4", "#77756F", "#2A2A2C", "#FF4D2E"
SCALE = [[0,"#4A4A4E"],[0.5,"#ECEAE4"],[1,HOT]]
POS = {"US":(38,-97),"GB":(54,-2),"DE":(51,10),"SG":(1.3,104),"JP":(36,138),"IN":(22,79),"CN":(35,104),"AE":(24,54),
       "HK":(22.3,114),"BR":(-10,-53),"MX":(23,-102),"ZA":(-29,24),"ID":(-2,118),"TR":(39,35),"NG":(9,8)}
FONT = "@import url('https://fonts.googleapis.com/css2?family=Syne:wght@700;800&family=Space+Grotesk:wght@400;500&display=swap');"
st.markdown(f"""<style>{FONT}
.stApp{{background:{BG}}} .block-container{{padding-top:3rem;max-width:1400px}}
html,body,p,label{{font-family:'Space Grotesk',sans-serif}}
h2,h3{{font-family:'Syne',sans-serif!important;border-top:1px solid {LINE};padding-top:18px!important}}
[data-testid="stMetric"]{{border-top:1px solid {INK};padding-top:10px}}
[data-testid="stMetricValue"]{{font-family:'Syne',sans-serif}}
</style>""", unsafe_allow_html=True)

HERO = """<style>__FONT__
body{margin:0;background:#0B0B0C;color:#ECEAE4;font-family:'Space Grotesk',sans-serif}
.g{display:grid;grid-template-columns:1fr 2fr 1fr;border:1px solid #2A2A2C;height:478px}
.c{padding:24px;display:flex;flex-direction:column;justify-content:space-between}
h1{font:800 34px/1.05 'Syne',sans-serif;margin:0} b{font:800 40px 'Syne',sans-serif;display:block}
small{color:#9a9890;font-size:13px} .m{position:relative;border-left:1px solid #2A2A2C;border-right:1px solid #2A2A2C;overflow:hidden}
.n{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;font:800 190px 'Syne',sans-serif;color:#1D1D1F}
canvas{position:absolute;inset:0;width:100%;height:100%;cursor:grab}
@media(max-width:700px){.g{grid-template-columns:1fr 1fr}.m{display:none}}
</style><div class="g"><div class="c"><h1>Money in motion</h1><small>Global trade payments: delay, failure and risk.<br>Synthetic data.</small>
<div><b>__COUNT__</b><small>payments analysed</small></div></div>
<div class="m"><div class="n">__RATE__</div><canvas id="v"></canvas></div>
<div class="c"><div><b>$__VALUE__ bn</b><small>total value</small></div><div><b style="color:#FF4D2E">$__LATE__ bn</b>
<small>failed or late</small></div><small>Centre figure: share of completed payments that missed SLA. Drag the sphere.</small></div></div>
<script>
const v=document.getElementById('v'),x=v.getContext('2d');let a=0,t=.35,d=null;
const P=[...Array(900)].map((_,i)=>{const y=1-2*(i+.5)/900,r=Math.sqrt(1-y*y),f=i*2.39996;return[Math.cos(f)*r,y,Math.sin(f)*r]});
v.onpointerdown=e=>d=[e.clientX,e.clientY];window.onpointerup=()=>d=null;
v.onpointermove=e=>{if(d){a+=(e.clientX-d[0])/150;t+=(e.clientY-d[1])/150;d=[e.clientX,e.clientY]}};
function draw(){const w=v.width=v.clientWidth,h=v.height=v.clientHeight,R=Math.min(w,h)*.4;if(!d)a+=.004;
P.forEach((p,i)=>{const X=p[0]*Math.cos(a)+p[2]*Math.sin(a),Z=p[2]*Math.cos(a)-p[0]*Math.sin(a),
Y=p[1]*Math.cos(t)-Z*Math.sin(t),D=p[1]*Math.sin(t)+Z*Math.cos(t),k=(D+2)/3;
x.globalAlpha=.15+.85*k*k;x.fillStyle=i%7?'#ECEAE4':'#FF4D2E';x.beginPath();x.arc(w/2+X*R,h/2+Y*R,.6+2*k,0,7);x.fill()});
requestAnimationFrame(draw)}draw();
</script>"""

def summarise(d, col):
    g = d.groupby(col).agg(payments=("payment_id","size"), value=("amount_usd","sum"), failed=("failed","sum"),
                           delayed=("delayed","sum"), done=("completed","sum")).reset_index()
    g["breach"] = 100*g.delayed/g.done.where(g.done > 0)
    g["failure"] = 100*g.failed/g.payments
    return g

def breach(d):
    return 100*d.delayed.sum()/d.completed.sum() if d.completed.sum() else 0

def show(fig, height=430, **kw):
    fig.update_layout(height=height, margin=dict(l=10, r=40, t=10, b=10), paper_bgcolor=BG, plot_bgcolor=BG,
                      font=dict(color=INK, family="Space Grotesk"), legend_title_text="")
    fig.update_xaxes(gridcolor=LINE, automargin=True, zeroline=False)
    fig.update_yaxes(gridcolor=LINE, automargin=True, zeroline=False)
    return st.plotly_chart(fig, theme=None, **kw)

def ranked(d, col, **kw):
    g = summarise(d, col).sort_values("breach")
    colours = [HOT if v > breach(d) else "#55555A" for v in g.breach]
    fig = go.Figure(go.Bar(x=g.breach, y=g[col], orientation="h", marker_color=colours, customdata=g[col],
                           text=[f"{v:.1f}%" for v in g.breach], textposition="outside", cliponaxis=False))
    fig.update_xaxes(visible=False)
    return show(fig, max(280, 32*len(g)+40), **kw)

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
hero = HERO
for key, val in {"__FONT__":FONT, "__COUNT__":f"{len(df):,}", "__RATE__":f"{breach(df):.0f}%",
                 "__VALUE__":f"{df.amount_usd.sum()/1e9:.2f}", "__LATE__":f"{late.amount_usd.sum()/1e9:.2f}"}.items():
    hero = hero.replace(key, val)
if hasattr(st, "iframe"):
    st.iframe(hero, height=482)
else:
    st.components.v1.html(hero, height=482)

page = st.radio("View", ["Executive briefing","3D global flows","3D risk lab","What-if simulator","Investigations"],
                horizontal=True, label_visibility="collapsed")

if page == "Executive briefing":
    manual, auto = df[df.stp_flag == 0], df[df.stp_flag == 1]
    for col, (label, value) in zip(st.columns(4), [("SLA breach, manual", f"{breach(manual):.1f}%"),
            ("SLA breach, straight-through", f"{breach(auto):.1f}%"), ("Failure rate", f"{100*df.failed.mean():.2f}%"),
            ("Anomaly alerts", f"{int(df.is_flagged.sum()):,}")]):
        col.metric(label, value)
    a, b = st.columns([3, 2], gap="large")
    with a:
        st.subheader("Where payments run late")
        st.caption("SLA breach rate by destination. Orange is above average. Click a bar to drill down.")
        event = ranked(df, "country", on_select="rerun", selection_mode="points", key="dest")
    with b:
        st.subheader("Why payments fail")
        r = df[df.failed == 1].failure_reason.value_counts().sort_values()
        if len(r):
            labels = r.index.str.replace("Compliance / sanctions screening hold rejected", "Compliance rejection")
            fig = go.Figure(go.Bar(x=r.values, y=labels, orientation="h", marker_color=INK,
                                   text=r.values, textposition="outside", cliponaxis=False))
            fig.update_xaxes(visible=False)
            show(fig, 320)
        else:
            st.write("No failures in this selection.")
    if event and event.selection.points:
        name = event.selection.points[0]["y"]
        d = df[df.country == name]
        st.subheader(f"{name}: {len(d):,} payments, ${d.amount_usd.sum()/1e6:,.0f} m")
        x, y = st.columns(2, gap="large")
        with x: ranked(d, "industry")
        with y: ranked(d, "payment_type")
    st.subheader("Value over time")
    m = summarise(df.assign(month=df.initiated_at.dt.strftime("%Y-%m")), "month")
    fig = go.Figure(go.Scatter(x=m.month, y=m.value, fill="tozeroy", line=dict(color=HOT, width=2, shape="spline"),
                               fillcolor="rgba(255,77,46,.12)"))
    show(fig, 300)

elif page == "3D global flows":
    st.subheader("Payment corridors on a rotating globe")
    n = st.slider("Corridors shown (largest by value)", 10, 80, 30)
    c = summarise(df, ["origin_country","destination_country"]).nlargest(n, "value")
    fig = go.Figure()
    for r in c.itertuples():
        (la1, lo1), (la2, lo2) = POS[r.origin_country], POS[r.destination_country]
        colour = HOT if r.breach > 18 else INK if r.breach > 12 else "#6E6E74"
        fig.add_trace(go.Scattergeo(lat=[la1,la2], lon=[lo1,lo2], mode="lines", line=dict(color=colour, width=1+5*r.value/c.value.max()),
            hoverinfo="text", text=f"{r.origin_country} to {r.destination_country}: ${r.value/1e6:,.0f} m, {r.breach:.1f}% breach",
            showlegend=False))
    fig.add_trace(go.Scattergeo(lat=[v[0] for v in POS.values()], lon=[v[1] for v in POS.values()], text=list(POS),
        mode="markers+text", textposition="top center", textfont=dict(color=INK),
        marker=dict(size=7, color=HOT), showlegend=False))
    fig.update_geos(projection_type="orthographic", projection_rotation=dict(lon=70, lat=20), showland=True,
                    landcolor="#1B1B1E", showocean=True, oceancolor=BG, showcountries=True, countrycolor="#45454A",
                    bgcolor="rgba(0,0,0,0)")
    fig.frames = [go.Frame(layout=dict(geo=dict(projection=dict(rotation=dict(lon=(70+a) % 360, lat=20))))) for a in range(0,361,6)]
    fig.update_layout(updatemenus=[dict(type="buttons", x=0, y=1, buttons=[
        dict(label="Rotate", method="animate", args=[None, dict(frame=dict(duration=80, redraw=True), fromcurrent=True)]),
        dict(label="Pause", method="animate", args=[[None], dict(mode="immediate", frame=dict(duration=0))])])])
    show(fig, 680)
    st.caption("Drag to spin. Grey: breach up to 12%. White: 12 to 18%. Orange: above 18%.")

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
        decreasing=dict(marker_color=INK), totals=dict(marker_color=HOT), increasing=dict(marker_color="#55555A")))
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
        hover_name="payment_id", hover_data=["amount_usd","country"], color_discrete_map={"Alert":HOT,"Other":DIM},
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
             color_discrete_map={True:HOT, False:INK}, title=f"{cust}: payment history, alerts in orange")
             .update_layout(showlegend=False))
