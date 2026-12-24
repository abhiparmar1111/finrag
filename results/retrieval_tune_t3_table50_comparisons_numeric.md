# Retrieval comparisons: tune_t3_table50 (numeric questions)

Data from commit `340acea-dirty`; comparisons computed at `fd7d3d9-dirty`.

Positive differences favour setup A; negative differences favour setup B.

| Scope | A - B | Metric | Diff | 95% CI | Wins / losses |
|---|---|---|---:|---:|---:|
| all | dense_rerank_table - dense_rerank | recall_at_5 | -0.0119 | [-0.0357, +0.0000] | 0 / 1 |
| all | dense_rerank_table - dense_rerank | mrr_at_10 | -0.0205 | [-0.0503, +0.0000] | 0 / 3 |
| single | dense_rerank_table - dense_rerank | recall_at_5 | -0.0119 | [-0.0357, +0.0000] | 0 / 1 |
| single | dense_rerank_table - dense_rerank | mrr_at_10 | -0.0040 | [-0.0196, +0.0089] | 2 / 4 |
