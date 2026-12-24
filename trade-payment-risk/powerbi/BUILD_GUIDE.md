# Power BI dashboard build guide
1. Get data > Text/CSV: load the four files in `powerbi/data`.
2. Model view, one-to-many, single direction:
   dim_customer[customer_id] > fact_payments[customer_id];
   dim_destination[country_code] > fact_payments[destination_country];
   dim_date[date] > fact_payments[date].
3. Mark dim_date as the date table. Sort dim_date[month] ascending.
4. Create each line of `measures.dax` as a New measure. Format rates as percentages.
5. Add slicers for year, industry, payment_type and country_name, then sync them across pages.

| Page | Visuals |
|---|---|
| Overview | Cards: Total Payments, Total Value USD, Failure Rate, Delay Rate; line: payments by month |
| Country and industry risk | Filled map of Delay Rate; bar: Failure Rate by industry; matrix: country x payment_type |
| Efficiency | STP Rate card; columns: Delay Rate by intermediary_count and by payment_type; bar: failure_reason |
| Anomalies | Flagged Payments card; table of payments filtered to is_flagged = 1, sorted by anomaly_score |

**Check:** with no filters, the cards should show 50,000 payments, 2.25% failure rate and 14.47% delay rate.
