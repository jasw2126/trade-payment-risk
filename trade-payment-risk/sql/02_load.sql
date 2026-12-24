-- Run from the project root
\copy trade.countries FROM 'data/raw/countries.csv' CSV HEADER
\copy trade.banks FROM 'data/raw/banks.csv' CSV HEADER
\copy trade.customers FROM 'data/raw/customers.csv' CSV HEADER
\copy trade.payments FROM 'data/processed/payments_clean.csv' CSV HEADER
ANALYZE;
