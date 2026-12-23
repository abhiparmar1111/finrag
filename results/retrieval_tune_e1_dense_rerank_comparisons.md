# Retrieval comparisons: tune_e1_dense_rerank

Data from commit `189be32`; comparisons computed at `6d15cff-dirty`.

Positive differences favour setup A; negative differences favour setup B.

| Scope | A - B | Metric | Diff | 95% CI | Wins / losses |
|---|---|---|---:|---:|---:|
| all | dense_rerank - dense | recall_at_5 | +0.0800 | [-0.0300, +0.1900] | 8 / 3 |
| all | dense_rerank - dense | mrr_at_10 | +0.0521 | [-0.0399, +0.1467] | 17 / 8 |
| all | dense_rerank - hybrid_rerank | recall_at_5 | +0.0800 | [+0.0200, +0.1600] | 5 / 0 |
| all | dense_rerank - hybrid_rerank | mrr_at_10 | +0.0374 | [-0.0089, +0.0927] | 9 / 4 |
| all | hybrid_rerank - hybrid | recall_at_5 | +0.0500 | [-0.0500, +0.1500] | 6 / 3 |
| all | hybrid_rerank - hybrid | mrr_at_10 | +0.0708 | [+0.0048, +0.1430] | 13 / 5 |
| single | dense_rerank - dense | recall_at_5 | +0.0600 | [-0.0600, +0.1800] | 9 / 5 |
| single | dense_rerank - dense | mrr_at_10 | +0.0383 | [-0.0399, +0.1165] | 16 / 11 |
| single | dense_rerank - hybrid_rerank | recall_at_5 | +0.0200 | [-0.0600, +0.1000] | 4 / 3 |
| single | dense_rerank - hybrid_rerank | mrr_at_10 | -0.0102 | [-0.0794, +0.0515] | 11 / 6 |
| single | hybrid_rerank - hybrid | recall_at_5 | -0.0100 | [-0.1400, +0.1200] | 7 / 6 |
| single | hybrid_rerank - hybrid | mrr_at_10 | +0.0793 | [-0.0110, +0.1801] | 15 / 13 |
