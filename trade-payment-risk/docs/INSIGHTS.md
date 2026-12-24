# Insights and risk mitigation (synthetic data, generator-designed patterns)

| Finding | Evidence | Recommended action |
|---|---|---|
| Intermediaries go with worse outcomes | Delay 10.3% (none) vs 53.8% (four); failure 1.6% vs 11.4% (only 193 payments with four) | Prefer direct correspondent routes on high-volume corridors |
| Non-STP payments perform worse | Delay 32.7% vs 11.4%; failure 4.5% vs 1.9% | Validate beneficiary and format fields at entry |
| Invalid beneficiary details lead failures | 498 of 1,126 failures (44.2%) | Account and name verification before release |
| Weekend initiation is often late | Delay 74.9% vs 11.7% | Show expected value date to clients; schedule before the weekend |
| After 16:00 initiation is slower | Delay 30.6% vs 12.2% | Warn at cut-off and queue for next business day |
| Manual review is a bottleneck | Delay 50.8% vs 13.0% | Prioritise the review queue by SLA time remaining; keep screening controls |
| Higher-index destinations | NG, TR, ZA, BR have the top risk index | Enhanced monitoring and longer quoted timelines |
| Higher-index industries | Energy, Metals & Mining, Textiles | Review document and SLA handling; differences are smaller than for countries |

## Limits
- These are associations, not proof of cause. Review also follows risk and amount.
- Confidence intervals for several industries overlap, so do not treat small ranking gaps as meaningful.
- The risk index is a simple 50/50 blend of failure and delay relative to average; the weights are a choice.
- Isolation Forest: precision 38.2%, recall 49.6% on injected anomalies (simple amount rule: 28.1% and 36.5%).
  Most alerts are not injected anomalies and half of those are missed, so it supports review and does not replace rules.
- Customer baselines use the whole period, so this is batch review, not real-time scoring.
