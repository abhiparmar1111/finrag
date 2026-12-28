# Retrieval comparisons: report_v2 vs report_v1ctrl (all questions)

Data from commit `07b7a45` vs `d64646f`; comparisons computed at `07b7a45-dirty`.

Positive differences favour setup A; negative differences favour setup B.

| Scope | A - B | Metric | Diff | 95% CI | Wins / losses |
|---|---|---|---:|---:|---:|
| all | dense_rerank - dense_rerank@report_v1ctrl | recall_at_5 | +0.0950 | [+0.0350, +0.1600] | 12 / 1 |
| all | dense_rerank - dense_rerank@report_v1ctrl | mrr_at_10 | +0.0469 | [+0.0066, +0.0871] | 31 / 10 |
| all | hybrid_rerank - hybrid_rerank@report_v1ctrl | recall_at_5 | +0.0950 | [+0.0300, +0.1650] | 13 / 2 |
| all | hybrid_rerank - hybrid_rerank@report_v1ctrl | mrr_at_10 | +0.0488 | [+0.0029, +0.0936] | 25 / 10 |
| single | dense_rerank - dense_rerank@report_v1ctrl | recall_at_5 | +0.0250 | [-0.0300, +0.0800] | 8 / 4 |
| single | dense_rerank - dense_rerank@report_v1ctrl | mrr_at_10 | +0.0282 | [-0.0052, +0.0638] | 25 / 14 |
| single | hybrid_rerank - hybrid_rerank@report_v1ctrl | recall_at_5 | +0.0350 | [+0.0050, +0.0750] | 4 / 0 |
| single | hybrid_rerank - hybrid_rerank@report_v1ctrl | mrr_at_10 | +0.0243 | [-0.0029, +0.0529] | 16 / 13 |
