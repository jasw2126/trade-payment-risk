\echo '1. Headline KPIs'
SELECT count(*) payments, round(sum(amount_usd)/1e9,2) value_usd_bn,
  round(100.0*count(*) FILTER (WHERE status='Failed')/count(*),2) failure_pct,
  round(100.0*sum(delayed)/count(*) FILTER (WHERE status='Completed'),2) delay_pct FROM trade.payments;
\echo '2. Top 10 corridors by delay rate (min 200 completed)'
SELECT origin_country||' > '||destination_country corridor, count(*) completed,
  round(100.0*avg(delayed),2) delay_pct FROM trade.payments WHERE status='Completed'
GROUP BY 1 HAVING count(*)>=200 ORDER BY delay_pct DESC LIMIT 10;
\echo '3. Monthly value, month-on-month change (window function)'
WITH m AS (SELECT date_trunc('month',initiated_at)::date AS month, sum(amount_usd) v FROM trade.payments GROUP BY 1)
SELECT month, round(v/1e6,1) value_usd_m, round(100*(v/lag(v) OVER (ORDER BY month)-1),1) mom_pct FROM m ORDER BY month DESC LIMIT 6;
\echo '4. Largest customer per industry (ranking)'
WITH t AS (SELECT c.industry, c.customer_id, sum(p.amount_usd) v,
  rank() OVER (PARTITION BY c.industry ORDER BY sum(p.amount_usd) DESC) r
  FROM trade.payments p JOIN trade.customers c USING (customer_id) GROUP BY 1,2)
SELECT industry, customer_id, round(v/1e6,1) value_usd_m FROM t WHERE r=1 ORDER BY v DESC;
\echo '5. Rapid repeats: 5+ payments, same customer and destination, within 1 hour'
WITH w AS (SELECT customer_id, destination_country, initiated_at, count(*) OVER (
  PARTITION BY customer_id, destination_country ORDER BY initiated_at
  RANGE BETWEEN INTERVAL '1 hour' PRECEDING AND CURRENT ROW) n FROM trade.payments)
SELECT count(DISTINCT (customer_id, destination_country, initiated_at::date)) bursts FROM w WHERE n>=5;
\echo '6. Failure reasons with share'
SELECT failure_reason, count(*) n, round(100.0*count(*)/sum(count(*)) OVER (),1) share_pct
FROM trade.payments WHERE status='Failed' GROUP BY 1 ORDER BY n DESC;
\echo '7. Processing hours percentiles by type'
SELECT payment_type, round(percentile_cont(0.5) WITHIN GROUP (ORDER BY processing_hours)::numeric,1) p50,
  round(percentile_cont(0.9) WITHIN GROUP (ORDER BY processing_hours)::numeric,1) p90
FROM trade.payments WHERE status='Completed' GROUP BY 1 ORDER BY p50;
