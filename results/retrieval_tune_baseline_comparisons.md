# Retrieval comparisons: tune_baseline

Commit: `7b230d3`

Positive differences favour setup A; negative differences favour setup B.

| Scope | A - B | Metric | Diff | 95% CI | Wins / losses |
|---|---|---|---:|---:|---:|
| all | dense - bm25 | recall_at_5 | +0.1900 | [+0.0800, +0.3100] | 12 / 1 |
| all | dense - bm25 | mrr_at_10 | +0.1663 | [+0.0785, +0.2633] | 20 / 2 |
| all | hybrid - dense | recall_at_5 | -0.0500 | [-0.1500, +0.0500] | 2 / 5 |
| all | hybrid - dense | mrr_at_10 | -0.0561 | [-0.1302, +0.0209] | 5 / 18 |
| all | hybrid_rerank - hybrid | recall_at_5 | +0.0500 | [-0.0500, +0.1500] | 6 / 3 |
| all | hybrid_rerank - hybrid | mrr_at_10 | +0.0708 | [+0.0048, +0.1430] | 13 / 5 |
| all | hybrid_rerank - dense | recall_at_5 | +0.0000 | [-0.0800, +0.0800] | 3 / 3 |
| all | hybrid_rerank - dense | mrr_at_10 | +0.0147 | [-0.0651, +0.0967] | 10 / 10 |
| single | dense - bm25 | recall_at_5 | +0.1500 | [+0.0100, +0.2900] | 14 / 6 |
| single | dense - bm25 | mrr_at_10 | +0.1547 | [+0.0574, +0.2558] | 23 / 9 |
| single | hybrid - dense | recall_at_5 | +0.0500 | [-0.0600, +0.1700] | 7 / 5 |
| single | hybrid - dense | mrr_at_10 | -0.0308 | [-0.1130, +0.0465] | 11 / 13 |
| single | hybrid_rerank - hybrid | recall_at_5 | -0.0100 | [-0.1400, +0.1200] | 7 / 6 |
| single | hybrid_rerank - hybrid | mrr_at_10 | +0.0793 | [-0.0110, +0.1801] | 15 / 13 |
| single | hybrid_rerank - dense | recall_at_5 | +0.0400 | [-0.0700, +0.1500] | 8 / 5 |
| single | hybrid_rerank - dense | mrr_at_10 | +0.0485 | [-0.0466, +0.1506] | 14 / 13 |
