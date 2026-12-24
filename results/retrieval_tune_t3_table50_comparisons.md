# Retrieval comparisons: tune_t3_table50 (all questions)

Data from commit `340acea-dirty`; comparisons computed at `fd7d3d9-dirty`.

Positive differences favour setup A; negative differences favour setup B.

| Scope | A - B | Metric | Diff | 95% CI | Wins / losses |
|---|---|---|---:|---:|---:|
| all | dense_rerank_table - dense_rerank | recall_at_5 | -0.0100 | [-0.0300, +0.0000] | 0 / 1 |
| all | dense_rerank_table - dense_rerank | mrr_at_10 | -0.0172 | [-0.0422, +0.0000] | 0 / 3 |
| single | dense_rerank_table - dense_rerank | recall_at_5 | -0.0100 | [-0.0300, +0.0000] | 0 / 1 |
| single | dense_rerank_table - dense_rerank | mrr_at_10 | -0.0034 | [-0.0165, +0.0075] | 2 / 4 |
