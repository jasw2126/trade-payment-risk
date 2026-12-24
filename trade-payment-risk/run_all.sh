#!/usr/bin/env bash
set -e
mkdir -p data/processed reports/figures
python src/01_generate_data.py
python src/02_validate_data.py
python src/03_clean_eda.py
psql -q -v ON_ERROR_STOP=1 -d tradedb -f sql/01_schema.sql -f sql/02_load.sql
psql -v ON_ERROR_STOP=1 -d tradedb -f sql/03_analysis.sql > reports/sql_results.txt
python src/04_risk_efficiency.py > reports/risk_efficiency.txt
python src/05_anomaly.py
python src/06_export_reports.py
