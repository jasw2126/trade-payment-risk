# Global Trade Finance & Payment Risk Analytics System
**Data disclaimer:** all data is synthetic and fictitious. Risk scores, industry effects and FX rates are
illustrative. Patterns reflect the generator's design, not real banking behaviour. Not affiliated with any bank.

## Run
    pip install -r requirements.txt
    createdb tradedb
    bash run_all.sh

## Structure
- `src/` generation, validation, cleaning/EDA, risk and efficiency, anomaly detection, exports
- `sql/` schema, load, analysis
- `reports/` summaries, figures, Excel report
- `powerbi/` DAX measures and build guide (the .pbix is built manually)
- `docs/` insights and resume text

## Headline results
50,000 payments, USD 5.37 bn, failure rate 2.25%, delay rate 14.47%. See `docs/INSIGHTS.md`.

## GitHub
    git init && git add . && git commit -m "Trade payment risk analytics"
    git branch -M main
    git remote add origin https://github.com/jasw2126/trade-payment-risk.git
    git push -u origin main

## Dashboard
    streamlit run app.py
No PostgreSQL needed; missing data is generated on first run.
