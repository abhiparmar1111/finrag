# Retrieval comparisons: tune_t1_table_route (all questions)

Data from commit `1e9792a`; comparisons computed at `6d0af6a`.

Positive differences favour setup A; negative differences favour setup B.

| Scope | A - B | Metric | Diff | 95% CI | Wins / losses |
|---|---|---|---:|---:|---:|
| all | dense_rerank_table - dense_rerank | recall_at_5 | +0.0000 | [+0.0000, +0.0000] | 0 / 0 |
| all | dense_rerank_table - dense_rerank | mrr_at_10 | +0.0000 | [+0.0000, +0.0000] | 0 / 0 |
| all | dense_rerank_table_all - dense_rerank_table | recall_at_5 | +0.0000 | [+0.0000, +0.0000] | 0 / 0 |
| all | dense_rerank_table_all - dense_rerank_table | mrr_at_10 | +0.0000 | [+0.0000, +0.0000] | 0 / 0 |
| all | hybrid_rerank_table - hybrid_rerank | recall_at_5 | +0.0000 | [+0.0000, +0.0000] | 0 / 0 |
| all | hybrid_rerank_table - hybrid_rerank | mrr_at_10 | -0.0019 | [-0.0056, +0.0000] | 0 / 2 |
| single | dense_rerank_table - dense_rerank | recall_at_5 | +0.0000 | [+0.0000, +0.0000] | 0 / 0 |
| single | dense_rerank_table - dense_rerank | mrr_at_10 | +0.0047 | [+0.0000, +0.0119] | 2 / 0 |
| single | dense_rerank_table_all - dense_rerank_table | recall_at_5 | +0.0000 | [+0.0000, +0.0000] | 0 / 0 |
| single | dense_rerank_table_all - dense_rerank_table | mrr_at_10 | +0.0000 | [+0.0000, +0.0000] | 0 / 0 |
| single | hybrid_rerank_table - hybrid_rerank | recall_at_5 | +0.0000 | [+0.0000, +0.0000] | 0 / 0 |
| single | hybrid_rerank_table - hybrid_rerank | mrr_at_10 | -0.0017 | [-0.0050, +0.0000] | 0 / 1 |
