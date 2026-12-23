# Retrieval comparisons: report_final

Data from commit `e3b2e1e`; comparisons computed at `e3b2e1e-dirty`.

Positive differences favour setup A; negative differences favour setup B.

| Scope | A - B | Metric | Diff | 95% CI | Wins / losses |
|---|---|---|---:|---:|---:|
| all | dense - bm25 | recall_at_5 | +0.1500 | [+0.0600, +0.2450] | 21 / 5 |
| all | dense - bm25 | mrr_at_10 | +0.0718 | [+0.0067, +0.1355] | 32 / 9 |
| all | hybrid - dense | recall_at_5 | +0.0150 | [-0.0650, +0.0950] | 10 / 9 |
| all | hybrid - dense | mrr_at_10 | +0.0212 | [-0.0259, +0.0702] | 14 / 21 |
| all | hybrid_rerank - hybrid | recall_at_5 | +0.0100 | [-0.0500, +0.0700] | 6 / 5 |
| all | hybrid_rerank - hybrid | mrr_at_10 | +0.0185 | [-0.0300, +0.0674] | 18 / 14 |
| all | hybrid_rerank - dense | recall_at_5 | +0.0250 | [-0.0500, +0.1050] | 10 / 8 |
| all | hybrid_rerank - dense | mrr_at_10 | +0.0397 | [-0.0063, +0.0890] | 21 / 19 |
| all | dense_rerank - dense | recall_at_5 | +0.0450 | [-0.0350, +0.1250] | 12 / 7 |
| all | dense_rerank - dense | mrr_at_10 | +0.0477 | [+0.0009, +0.0982] | 24 / 17 |
| all | dense_rerank - hybrid_rerank | recall_at_5 | +0.0200 | [-0.0250, +0.0650] | 5 / 2 |
| all | dense_rerank - hybrid_rerank | mrr_at_10 | +0.0079 | [-0.0101, +0.0267] | 18 / 7 |
| single | dense - bm25 | recall_at_5 | +0.1450 | [+0.0450, +0.2400] | 24 / 8 |
| single | dense - bm25 | mrr_at_10 | +0.0813 | [+0.0124, +0.1523] | 42 / 19 |
| single | hybrid - dense | recall_at_5 | +0.0250 | [-0.0450, +0.1000] | 11 / 8 |
| single | hybrid - dense | mrr_at_10 | +0.0147 | [-0.0485, +0.0786] | 22 / 29 |
| single | hybrid_rerank - hybrid | recall_at_5 | +0.0150 | [-0.0450, +0.0750] | 7 / 6 |
| single | hybrid_rerank - hybrid | mrr_at_10 | -0.0162 | [-0.0660, +0.0326] | 19 / 25 |
| single | hybrid_rerank - dense | recall_at_5 | +0.0400 | [-0.0450, +0.1300] | 15 / 11 |
| single | hybrid_rerank - dense | mrr_at_10 | -0.0015 | [-0.0559, +0.0525] | 27 / 28 |
| single | dense_rerank - dense | recall_at_5 | +0.0550 | [-0.0250, +0.1350] | 14 / 8 |
| single | dense_rerank - dense | mrr_at_10 | +0.0290 | [-0.0241, +0.0846] | 30 / 23 |
| single | dense_rerank - hybrid_rerank | recall_at_5 | +0.0150 | [-0.0500, +0.0800] | 7 / 5 |
| single | dense_rerank - hybrid_rerank | mrr_at_10 | +0.0305 | [+0.0001, +0.0639] | 25 / 8 |
