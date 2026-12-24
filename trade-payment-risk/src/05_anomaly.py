"""Phase 5: Isolation Forest. Labels are used ONLY to evaluate, never to train."""
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

ROOT = Path(__file__).resolve().parents[1]
p = pd.read_csv(ROOT/"data/processed/payments_clean.csv", parse_dates=["initiated_at"])
p = p.sort_values(["customer_id","initiated_at"]).reset_index(drop=True)
g = p.groupby("customer_id")

# Batch review: customer baselines use the whole period (not suitable as-is for real-time scoring)
X = pd.DataFrame(index=p.index)
X["log_amount"] = np.log(p.amount_usd)
X["vs_customer_median"] = np.log(p.amount_usd / g.amount_usd.transform("median"))
X["hours_from_midday"] = (p.initiated_at.dt.hour - 12).abs()
X["destination_share"] = (p.groupby(["customer_id","destination_country"]).payment_id.transform("size")
                          / g.payment_id.transform("size"))
X["payments_last_hour"] = (p.set_index("initiated_at").groupby("customer_id").amount_usd
                           .rolling("1h").count().to_numpy())

model = IsolationForest(n_estimators=300, contamination=0.02, random_state=42)  # 2% = review capacity assumption
p["is_flagged"] = (model.fit_predict(X) == -1).astype(int)
p["anomaly_score"] = -model.score_samples(X)

truth = pd.read_csv(ROOT/"data/ground_truth/anomaly_labels.csv")
p = p.merge(truth, on="payment_id", how="left")
real, flag = p.anomaly_type.notna(), p.is_flagged == 1
tp = (real & flag).sum()
lines = [f"Flagged {flag.sum()} | injected {real.sum()} | correctly flagged {tp}",
         f"Precision {tp/flag.sum():.1%} | Recall {tp/real.sum():.1%}",
         "Recall by type (%):", p[real].groupby("anomaly_type").is_flagged.mean().mul(100).round(1).to_string()]
# Baseline: the same number of alerts, ranked by amount relative to customer median
base = X.vs_customer_median.rank(ascending=False, method="first") <= flag.sum()
lines.append(f"Simple amount-rule baseline: precision {(base&real).sum()/base.sum():.1%} | recall {(base&real).sum()/real.sum():.1%}")
print("\n".join(lines))
(ROOT/"reports/anomaly_evaluation.txt").write_text("\n".join(lines))
p[["payment_id","anomaly_score","is_flagged"]].to_csv(ROOT/"data/processed/anomaly_scores.csv", index=False)
