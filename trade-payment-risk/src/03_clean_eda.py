"""Phase 3: clean raw payments and run exploratory analysis."""
from pathlib import Path
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
raw = pd.read_csv(ROOT/"data/raw/payments_raw.csv")
rate = pd.read_csv(ROOT/"data/raw/countries.csv").set_index("currency").usd_rate

p = raw.drop_duplicates().copy()
p["currency"] = p.currency.str.strip().str.upper()
p["status"] = p.status.str.strip().str.title()
p["amount"] = p.amount.abs()                                   # sign-entry errors
p["amount_usd"] = p.amount_usd.fillna((p.amount * p.currency.map(rate)).round(2))
p["channel"] = p.channel.fillna("Unknown")                     # do not guess
p["delayed"] = ((p.status == "Completed") & (p.processing_hours > p.sla_hours)).astype(int)
p = p.sort_values("payment_id")

assert len(p) == 50_000 and p.payment_id.is_unique
assert p[["amount","amount_usd","currency"]].notna().all().all() and (p.amount > 0).all()
assert set(p.status) == {"Completed","Failed"} and set(p.currency) <= set(rate.index)
p.to_csv(ROOT/"data/processed/payments_clean.csv", index=False)

print(f"Rows {len(raw)} -> {len(p)} | total value USD {p.amount_usd.sum()/1e9:.2f} bn")
print(p[["amount_usd","processing_hours"]].describe(percentiles=[.5,.9,.99]).round(1).to_string())

fig = ROOT/"reports/figures"
def save(name, title):
    plt.title(title); plt.tight_layout(); plt.savefig(fig/name, dpi=110); plt.close()
t = pd.to_datetime(p.initiated_at)
p.groupby(t.dt.to_period("M")).size().plot(figsize=(9,4)); save("monthly_volume.png","Payments per month")
np.log10(p.amount_usd).plot.hist(bins=60, figsize=(9,4)); plt.xlabel("log10(USD)"); save("amount_distribution.png","Payment amounts (log scale)")
p.payment_type.value_counts().plot.barh(figsize=(9,4)); save("payment_types.png","Payments by type")
p.groupby("destination_country").delayed.sum().div(p[p.status=="Completed"].groupby("destination_country").size()).mul(100).sort_values().plot.barh(figsize=(9,5))
save("delay_by_country.png","Delay rate % by destination (synthetic)")
