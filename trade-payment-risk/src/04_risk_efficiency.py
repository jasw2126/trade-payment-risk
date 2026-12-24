"""Phases 4, 6, 7: delay/failure, country and industry risk, processing efficiency."""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
p = pd.read_csv(ROOT/"data/processed/payments_clean.csv", parse_dates=["initiated_at"])
p = p.merge(pd.read_csv(ROOT/"data/raw/customers.csv")[["customer_id","industry","segment"]], on="customer_id")
p["failed"] = (p.status == "Failed").astype(int)
p["delay_c"] = p.delayed.where(p.failed == 0)           # delay rate uses completed only
p["weekend"] = (p.initiated_at.dt.dayofweek >= 5).astype(int)
p["after_cutoff"] = (p.initiated_at.dt.hour >= 16).astype(int)

def summary(col):
    g = p.groupby(col).agg(payments=("payment_id","size"), failed=("failed","sum"),
        completed=("delay_c","count"), delayed=("delay_c","sum"), value_usd=("amount_usd","sum"),
        median_hours=("processing_hours","median"), stp_rate=("stp_flag","mean"))
    n, r = g.payments, g.failed/g.payments
    half = 1.96*np.sqrt(r*(1-r)/n)                      # approximate 95% interval
    g["failure_pct"], g["fail_ci_low"], g["fail_ci_high"] = r*100, (r-half).clip(0)*100, (r+half)*100
    g["delay_pct"] = g.delayed/g.completed*100
    g["stp_rate"] *= 100
    return g.round(2)

out = ROOT/"reports"
for col in ["destination_country","industry","payment_type","channel","intermediary_count",
            "stp_flag","manual_review","weekend","after_cutoff"]:
    t = summary(col)
    if col in ("destination_country","industry"):
        # relative index: 50% failure, 50% delay, each as a ratio to the portfolio average (1.0 = average)
        t["risk_index"] = (0.5*t.failure_pct/(p.failed.mean()*100) + 0.5*t.delay_pct/(p.delay_c.mean()*100)).round(2)
        t = t.sort_values("risk_index", ascending=False)
    t.to_csv(out/f"summary_{col}.csv")
    print(f"\n== {col} ==")
    print(t[["payments","failure_pct","fail_ci_low","fail_ci_high","delay_pct","median_hours"]+(["risk_index"] if "risk_index" in t else [])].to_string())
reasons = p[p.failed == 1].failure_reason.value_counts()
reasons.to_csv(out/"summary_failure_reason.csv"); print("\n", reasons.to_string())
