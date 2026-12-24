DROP SCHEMA IF EXISTS trade CASCADE;
CREATE SCHEMA trade;
CREATE TABLE trade.countries (country_code char(2) PRIMARY KEY, country_name text NOT NULL,
  currency char(3) NOT NULL UNIQUE, usd_rate numeric NOT NULL, risk_score int CHECK (risk_score BETWEEN 1 AND 5));
CREATE TABLE trade.banks (bank_id text PRIMARY KEY, bank_name text NOT NULL,
  country_code char(2) REFERENCES trade.countries);
CREATE TABLE trade.customers (customer_id text PRIMARY KEY, customer_name text NOT NULL, industry text NOT NULL,
  segment text NOT NULL, country_code char(2) REFERENCES trade.countries);
CREATE TABLE trade.payments (payment_id text PRIMARY KEY,
  customer_id text NOT NULL REFERENCES trade.customers,
  sender_bank_id text REFERENCES trade.banks, receiver_bank_id text REFERENCES trade.banks,
  origin_country char(2) REFERENCES trade.countries, destination_country char(2) REFERENCES trade.countries,
  payment_type text, channel text, currency char(3) REFERENCES trade.countries(currency),
  amount numeric(18,2) CHECK (amount > 0), amount_usd numeric(18,2) CHECK (amount_usd > 0),
  initiated_at timestamp NOT NULL, completed_at timestamp, processing_hours numeric, sla_hours int,
  intermediary_count int, stp_flag int, manual_review int,
  status text CHECK (status IN ('Completed','Failed')), failure_reason text, delayed int,
  CHECK (origin_country <> destination_country), CHECK (completed_at IS NULL OR completed_at > initiated_at));
CREATE INDEX ON trade.payments (customer_id, initiated_at);
CREATE INDEX ON trade.payments (destination_country);
