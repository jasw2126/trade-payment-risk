"""Phase 1: synthetic cross-border payment data. All entities and risk scores are fictitious/illustrative."""
from pathlib import Path
import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
N, N_CUST, N_BANK = 50_000, 1_500, 120
ROOT = Path(__file__).resolve().parents[1]
RAW, TRUTH = ROOT / "data/raw", ROOT / "data/ground_truth"
RAW.mkdir(parents=True, exist_ok=True)
TRUTH.mkdir(parents=True, exist_ok=True)

# ---------- Reference data ----------
# code, name, currency, USD per 1 unit (static assumption), SYNTHETIC risk score 1-5, share
countries = pd.DataFrame([
    ("US","United States","USD",1.00,1,.16), ("GB","United Kingdom","GBP",1.27,1,.09),
    ("DE","Germany","EUR",1.08,1,.09), ("SG","Singapore","SGD",0.74,1,.08),
    ("JP","Japan","JPY",0.0067,1,.06), ("IN","India","INR",0.012,2,.11),
    ("CN","China","CNY",0.14,2,.11), ("AE","United Arab Emirates","AED",0.272,2,.07),
    ("HK","Hong Kong","HKD",0.128,2,.05), ("BR","Brazil","BRL",0.19,3,.05),
    ("MX","Mexico","MXN",0.055,3,.04), ("ZA","South Africa","ZAR",0.055,3,.03),
    ("ID","Indonesia","IDR",0.000063,3,.03), ("TR","Turkey","TRY",0.029,4,.02),
    ("NG","Nigeria","NGN",0.00065,4,.01)],
    columns=["country_code","country_name","currency","usd_rate","risk_score","weight"])
codes = countries.country_code.to_numpy()
w = countries.weight.to_numpy() / countries.weight.sum()
ref = countries.set_index("country_code")

banks = pd.DataFrame({"bank_id":[f"BNK{i:04d}" for i in range(1, N_BANK+1)],
                      "country_code":np.r_[codes, rng.choice(codes, N_BANK-len(codes), p=w)]})
banks.insert(1, "bank_name", [f"Synthetic Bank {i:03d}" for i in range(1, N_BANK+1)])

industries = ["Manufacturing","Electronics","Pharmaceuticals","Textiles","Automotive",
              "Energy","Agriculture","Metals & Mining","IT Services","Retail"]
customers = pd.DataFrame({
    "customer_id":[f"CUS{i:05d}" for i in range(1, N_CUST+1)],
    "customer_name":[f"Synthetic Trading Co {i:04d}" for i in range(1, N_CUST+1)],
    "industry":rng.choice(industries, N_CUST),
    "segment":rng.choice(["SME","Mid-Market","Large Corporate"], N_CUST, p=[.55,.30,.15]),
    "country_code":rng.choice(codes, N_CUST, p=w)})
size = customers.segment.map({"SME":0.4,"Mid-Market":1.0,"Large Corporate":3.0}).to_numpy()

def pick_corridors(home):                 # each customer has 4 usual destinations
    mask = codes != home
    return rng.choice(codes[mask], 4, replace=False, p=w[mask]/w[mask].sum())
usual = [pick_corridors(h) for h in customers.country_code]

# ---------- Payments ----------
types = np.array(["Wire Transfer","Open Account","Supply Chain Finance",
                  "Documentary Collection","Letter of Credit"])
type_p = [.42,.25,.12,.09,.12]
median_usd = dict(zip(types, [25_000, 60_000, 80_000, 120_000, 250_000]))
base_hrs   = dict(zip(types, [8, 18, 16, 72, 60]))
sla_hrs    = dict(zip(types, [24, 48, 48, 168, 120]))

cust = rng.integers(0, N_CUST, N)
ptype = rng.choice(types, N, p=type_p)
dest = np.array([rng.choice(usual[c]) for c in cust])

days = pd.date_range("2025-01-01", "2026-11-30")
dw = np.where(days.dayofweek < 5, 1.0, 0.12)
date = days[rng.choice(len(days), N, p=dw/dw.sum())]
hour = np.clip(rng.normal(12.5, 3, N).astype(int), 6, 21)
second = rng.integers(0, 3600, N)
amount_usd = np.array([median_usd[t] for t in ptype]) * size[cust] * rng.lognormal(0, .7, N)

# ---------- Injected anomalies (~1.5%); labels saved separately ----------
label = np.full(N, "", dtype=object)
pool = rng.permutation(N)
spike, night, corridor = pool[:250], pool[250:450], pool[450:650]
repeat = pool[650:770].reshape(20, 6)       # 20 bursts of 6 payments
amount_usd[spike] *= rng.uniform(10, 25, len(spike));  label[spike] = "amount_spike"
hour[night] = rng.integers(0, 5, len(night))
amount_usd[night] *= rng.uniform(4, 8, len(night));    label[night] = "off_hours_large"
for i in corridor:
    home = customers.country_code.iat[cust[i]]
    dest[i] = rng.choice([c for c in codes if c != home and c not in usual[cust[i]]])
amount_usd[corridor] *= rng.uniform(3, 7, len(corridor)); label[corridor] = "unusual_corridor"
date_arr = date.to_numpy().copy()
for g in repeat:
    f = g[0]
    cust[g], dest[g], ptype[g] = cust[f], dest[f], "Wire Transfer"
    date_arr[g], hour[g] = date_arr[f], hour[f]
    second[g] = np.sort(rng.integers(0, 3600, 6))
    amount_usd[g] = amount_usd[f] * rng.uniform(.98, 1.02, 6)
    label[g] = "rapid_repeat"

ts = pd.DatetimeIndex(date_arr) + pd.to_timedelta(hour*3600 + second, unit="s")

# ---------- Processing, delay and failure (designed relationships) ----------
risk = ref.loc[dest, "risk_score"].to_numpy()
inter = np.clip(rng.poisson(0.25 + 0.3*(risk-1)), 0, 4)
stp = rng.random(N) < (0.90 - 0.05*inter - 0.03*(risk-1))   # straight-through processing
review = rng.random(N) < (0.02 + 0.025*(risk-1) + 0.08*(amount_usd > 1_000_000))
# Assumed industry effect (multiplier on delay hours and failure probability)
ind_factor = customers.industry.map({"Energy":1.20,"Metals & Mining":1.20,"Textiles":1.12,
    "Agriculture":1.12,"Pharmaceuticals":1.05,"IT Services":0.85,"Retail":0.92}).fillna(1.0).to_numpy()[cust]
after_cutoff, weekend = hour >= 16, ts.dayofweek >= 5
hours = (np.array([base_hrs[t] for t in ptype]) * rng.lognormal(0, .45, N)
         * (1 + .10*(risk-1)) * (1 + .18*inter) * np.where(stp, 1, 1.5)
         * np.where(review, 1.9, 1) * ind_factor + 12*after_cutoff + 30*weekend)

p_fail = .008 + .007*(risk-1) + .008*inter + .02*(~stp) + .03*review
failed = rng.random(N) < p_fail * ind_factor
reasons = ["Invalid beneficiary details","Compliance / sanctions screening hold rejected",
           "Insufficient funds","Document discrepancy","Intermediary bank rejection","Cut-off / technical error"]
reason = rng.choice(reasons, N, p=[.28,.17,.18,.15,.12,.10])
trade_doc = np.isin(ptype, ["Letter of Credit","Documentary Collection"])
reason[(reason == "Document discrepancy") & ~trade_doc] = "Invalid beneficiary details"
reason[(reason == "Intermediary bank rejection") & (inter == 0)] = "Invalid beneficiary details"

cur = ref.loc[dest, "currency"].to_numpy()
cur = np.where(rng.random(N) < .45, "USD", cur)              # many trades settle in USD
rate = countries.set_index("currency").usd_rate
bank_by_cc = banks.groupby("country_code").bank_id.apply(list).to_dict()
home_cc = customers.country_code.to_numpy()[cust]
hours = hours.round(2)

pay = pd.DataFrame({
    "customer_id":customers.customer_id.to_numpy()[cust],
    "sender_bank_id":[rng.choice(bank_by_cc[c]) for c in home_cc],
    "receiver_bank_id":[rng.choice(bank_by_cc[c]) for c in dest],
    "origin_country":home_cc, "destination_country":dest,
    "payment_type":ptype,
    "channel":rng.choice(["SWIFT","API","Online Portal","Branch"], N, p=[.55,.20,.18,.07]),
    "currency":cur,
    "amount":(amount_usd / rate.loc[cur].to_numpy()).round(2),
    "amount_usd":amount_usd.round(2),
    "initiated_at":ts,
    "completed_at":pd.Series(ts + pd.to_timedelta(np.round(hours*3600), unit="s")).where(~failed),
    "processing_hours":hours,               # for failures: hours until rejection
    "sla_hours":[sla_hrs[t] for t in ptype],
    "intermediary_count":inter, "stp_flag":stp.astype(int), "manual_review":review.astype(int),
    "status":np.where(failed, "Failed", "Completed"),
    "failure_reason":np.where(failed, reason, None)})
pay["anomaly_type"] = label
pay = pay.sort_values("initiated_at").reset_index(drop=True)
pay.insert(0, "payment_id", [f"PAY{i:07d}" for i in range(1, N+1)])

pay.loc[pay.anomaly_type != "", ["payment_id","anomaly_type"]].to_csv(TRUTH/"anomaly_labels.csv", index=False)
pay = pay.drop(columns="anomaly_type")

# ---------- Deliberate data-quality problems (for Phase 3) ----------
log = []
def corrupt(col, n, issue, func, eligible=None):
    idx = rng.choice(pay.index if eligible is None else eligible, n, replace=False)
    pay.loc[idx, col] = func(pay.loc[idx, col])
    log.extend((pay.at[i,"payment_id"], col, issue) for i in idx)

corrupt("channel", 750, "missing", lambda s: None)
corrupt("currency", 1000, "case_or_space", lambda s: " " + s.str.lower() + " ")
corrupt("status", 500, "inconsistent_case", lambda s: s.str.upper())
corrupt("amount_usd", 250, "missing", lambda s: np.nan)
corrupt("amount", 50, "negative_sign", lambda s: -s)
dups = pay.sample(500, random_state=7)
log.extend((p, "ALL", "duplicate_row") for p in dups.payment_id)
pay = pd.concat([pay, dups]).sample(frac=1, random_state=11)

countries.drop(columns="weight").to_csv(RAW/"countries.csv", index=False)
banks.to_csv(RAW/"banks.csv", index=False)
customers.to_csv(RAW/"customers.csv", index=False)
pay.to_csv(RAW/"payments_raw.csv", index=False)
pd.DataFrame(log, columns=["payment_id","column","issue"]).to_csv(TRUTH/"injected_issues.csv", index=False)
print("Saved", len(pay), "raw payment rows to", RAW)
