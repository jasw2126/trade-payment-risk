# Global Trade Finance & Payment Risk Analytics System

An end-to-end analytics project on international trade payments: where they run late, why they fail, which ones look unusual and what could improve processing.

**[View the live dashboard](https://trade-payment-risk-yirjubnsftyb6vhyxryxgy.streamlit.app)**

> All data is synthetic. Banks and companies are fictitious, and country risk scores, industry effects and FX rates are assumptions. Patterns reflect how the data was generated, not real banking behaviour. Not affiliated with any bank.

## Headline results

| Measure | Result |
|---|---|
| Payments analysed | 50,000 (USD 5.37 bn) |
| Failure rate | 2.25% |
| SLA breach rate (completed payments) | 14.47% |
| SLA breaches: manual vs straight-through | 32.7% vs 11.4% |
| Leading failure reason | Invalid beneficiary details (44.2% of failures) |
| Anomaly detection (Isolation Forest) | 38.2% precision, 49.6% recall |
| Amount-only rule, for comparison | 28.1% precision, 36.5% recall |

## How it works

1. **Generate** synthetic payments with deliberate data errors and anomalies (Python, NumPy, Pandas).
2. **Clean and explore** the data (Pandas, Matplotlib).
3. **Store and query** it (PostgreSQL, CTEs and window functions).
4. **Analyse** delays, failures, country and industry risk, and processing efficiency.
5. **Detect** unusual payments (scikit-learn Isolation Forest).
6. **Present** the results (Streamlit, Plotly, Excel).

## Dashboard

- **Executive briefing:** key measures, late payments by destination with drill-down, failure reasons and value trend
- **3D global flows:** payment corridors on a rotating globe
- **3D risk lab:** country risk and delay surface
- **What-if simulator:** estimated effect of process improvements
- **Investigations:** anomaly alerts with customer history and CSV download

## Run the dashboard

```bash
pip install -r requirements.txt
streamlit run app.py
```

PostgreSQL is not needed. Missing data is generated on the first run.

## Run the full pipeline

Requires PostgreSQL and a Bash shell (Git Bash on Windows).

```bash
createdb tradedb
bash run_all.sh
```

## Project structure

| Path | Contents |
|---|---|
| `app.py` | Streamlit dashboard |
| `src/` | Data generation, validation, cleaning, analysis, anomaly detection, exports |
| `sql/` | Schema, data load and analysis queries |
| `reports/` | Charts, summaries and Excel report |
| `powerbi/` | DAX measures and build guide (no `.pbix` included) |
| `docs/` | Insights and resume description |

See [`docs/INSIGHTS.md`](docs/INSIGHTS.md) for findings and recommendations.

## Limitations

- Results show associations built into synthetic data, not proven causes.
- An anomaly alert needs human review and is not proof of fraud.
- Customer baselines use the whole period, so scoring is batch review, not real time.
- What-if estimates are directional, and their effects can overlap.

## Author

**Jaswin B**: [GitHub](https://github.com/jasw2126) | [LinkedIn](https://www.linkedin.com/in/jaswin-b-a201a3291/)
