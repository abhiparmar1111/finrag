# Retrieval comparisons: report_v2 vs report_v1ctrl (numeric questions)

Data from commit `07b7a45` vs `d64646f`; comparisons computed at `07b7a45-dirty`.

Positive differences favour setup A; negative differences favour setup B.

| Scope | A - B | Metric | Diff | 95% CI | Wins / losses |
|---|---|---|---:|---:|---:|
| all | dense_rerank - dense_rerank@report_v1ctrl | recall_at_5 | +0.1234 | [+0.0455, +0.2078] | 12 / 1 |
| all | dense_rerank - dense_rerank@report_v1ctrl | mrr_at_10 | +0.0775 | [+0.0344, +0.1247] | 29 / 5 |
| all | hybrid_rerank - hybrid_rerank@report_v1ctrl | recall_at_5 | +0.1364 | [+0.0649, +0.2143] | 12 / 0 |
| all | hybrid_rerank - hybrid_rerank@report_v1ctrl | mrr_at_10 | +0.0718 | [+0.0277, +0.1216] | 23 / 6 |
| single | dense_rerank - dense_rerank@report_v1ctrl | recall_at_5 | +0.0584 | [+0.0000, +0.1234] | 8 / 2 |
| single | dense_rerank - dense_rerank@report_v1ctrl | mrr_at_10 | +0.0486 | [+0.0117, +0.0900] | 24 / 9 |
| single | hybrid_rerank - hybrid_rerank@report_v1ctrl | recall_at_5 | +0.0455 | [+0.0065, +0.0974] | 4 / 0 |
| single | hybrid_rerank - hybrid_rerank@report_v1ctrl | mrr_at_10 | +0.0309 | [-0.0003, +0.0640] | 14 / 9 |
