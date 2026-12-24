"""Phase 1 checks. Stops with an AssertionError if anything is wrong."""
from pathlib import Path
import pandas as pd

D = Path(__file__).resolve().parents[1] / "data"
c, b, u, p, truth, issues = [pd.read_csv(D/f) for f in (
    "raw/countries.csv","raw/banks.csv","raw/customers.csv","raw/payments_raw.csv",
    "ground_truth/anomaly_labels.csv","ground_truth/injected_issues.csv")]

def check(name, ok):
    print(("PASS " if ok else "FAIL ") + name)
    assert ok, name

q = p.drop_duplicates().copy()
q["status"] = q.status.str.title()
t0, t1 = pd.to_datetime(q.initiated_at), pd.to_datetime(q.completed_at)
done = q.status == "Completed"

check("50,000 unique payments after removing exact duplicates", len(q) == 50_000 and q.payment_id.is_unique)
check("500 duplicate rows present", p.duplicated().sum() == 500)
check("customer foreign keys valid", q.customer_id.isin(u.customer_id).all())
check("bank foreign keys valid", q.sender_bank_id.isin(b.bank_id).all() and q.receiver_bank_id.isin(b.bank_id).all())
check("country foreign keys valid", q.origin_country.isin(c.country_code).all() and q.destination_country.isin(c.country_code).all())
check("all payments cross-border", (q.origin_country != q.destination_country).all())
check("completion after initiation", (t1[done] > t0[done]).all())
check("failed payments: no completion time, has reason", t1[~done].isna().all() and q.failure_reason[~done].notna().all())
check("injected missing channels = 750", q.channel.isna().sum() == 750)
check("injected missing amount_usd = 250", q.amount_usd.isna().sum() == 250)
check("injected negative amounts = 50", (q.amount < 0).sum() == 50)
check("anomaly labels exist in data", truth.payment_id.isin(q.payment_id).all())

late = q.processing_hours > q.sla_hours
q["risk"] = q.destination_country.map(c.set_index("country_code").risk_score)
q["delayed"] = done & late
print(f"\nDates: {t0.min():%Y-%m-%d} to {t0.max():%Y-%m-%d}")
print(f"Failure rate: {(~done).mean():.2%}")
print(f"Delay rate (completed only): {late[done].mean():.2%}")
print(f"Anomaly share: {len(truth)/len(q):.2%}")
print(truth.anomaly_type.value_counts().to_string())
print("\nBy synthetic risk score (%):")
print(pd.DataFrame({"failed": (~done).groupby(q.risk).mean(),
                    "delayed": late[done].groupby(q.risk[done]).mean()}).mul(100).round(2).to_string())
print("\nBy payment type:")
print(q.groupby("payment_type").agg(n=("payment_id","size"), median_usd=("amount_usd","median"),
                                    median_hours=("processing_hours","median")).round(1).to_string())

q = q.merge(u[["customer_id","industry"]], on="customer_id")
d = q.status == "Completed"
print("\nBy industry (%):")
print(pd.DataFrame({"failed": (~d).groupby(q.industry).mean(),
                    "delayed": q[d].delayed.groupby(q[d].industry).mean()}).mul(100).round(2).to_string())
