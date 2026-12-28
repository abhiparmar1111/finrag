# Retrieval comparisons: tune_v2 vs tune_v1ctrl (all questions)

Data from commit `873f276-dirty` vs `873f276`; comparisons computed at `873f276-dirty`.

Positive differences favour setup A; negative differences favour setup B.

| Scope | A - B | Metric | Diff | 95% CI | Wins / losses |
|---|---|---|---:|---:|---:|
| all | bm25 - bm25@tune_v1ctrl | recall_at_5 | +0.0800 | [+0.0200, +0.1600] | 4 / 0 |
| all | bm25 - bm25@tune_v1ctrl | mrr_at_10 | +0.0430 | [+0.0104, +0.0874] | 9 / 1 |
| all | dense - dense@tune_v1ctrl | recall_at_5 | +0.0400 | [-0.0300, +0.1200] | 4 / 1 |
| all | dense - dense@tune_v1ctrl | mrr_at_10 | +0.0368 | [-0.0289, +0.1094] | 11 / 8 |
| all | dense_rerank - dense_rerank@tune_v1ctrl | recall_at_5 | +0.0500 | [-0.0500, +0.1500] | 6 / 4 |
| all | dense_rerank - dense_rerank@tune_v1ctrl | mrr_at_10 | +0.0342 | [-0.0359, +0.1047] | 13 / 9 |
| all | hybrid - hybrid@tune_v1ctrl | recall_at_5 | +0.1100 | [+0.0400, +0.2000] | 7 / 0 |
| all | hybrid - hybrid@tune_v1ctrl | mrr_at_10 | +0.0533 | [-0.0116, +0.1135] | 12 / 6 |
| all | hybrid_rerank - hybrid_rerank@tune_v1ctrl | recall_at_5 | +0.0800 | [-0.0200, +0.1900] | 7 / 2 |
| all | hybrid_rerank - hybrid_rerank@tune_v1ctrl | mrr_at_10 | +0.0500 | [-0.0172, +0.1206] | 12 / 5 |
| single | bm25 - bm25@tune_v1ctrl | recall_at_5 | +0.0800 | [+0.0100, +0.1700] | 5 / 1 |
| single | bm25 - bm25@tune_v1ctrl | mrr_at_10 | +0.0235 | [-0.0092, +0.0548] | 13 / 2 |
| single | dense - dense@tune_v1ctrl | recall_at_5 | +0.0200 | [-0.0900, +0.1300] | 5 / 4 |
| single | dense - dense@tune_v1ctrl | mrr_at_10 | +0.0617 | [-0.0128, +0.1435] | 13 / 11 |
| single | dense_rerank - dense_rerank@tune_v1ctrl | recall_at_5 | +0.0600 | [-0.0200, +0.1500] | 6 / 2 |
| single | dense_rerank - dense_rerank@tune_v1ctrl | mrr_at_10 | +0.0215 | [-0.0364, +0.0800] | 12 / 8 |
| single | hybrid - hybrid@tune_v1ctrl | recall_at_5 | +0.0700 | [-0.0300, +0.1700] | 8 / 2 |
| single | hybrid - hybrid@tune_v1ctrl | mrr_at_10 | +0.0538 | [-0.0121, +0.1277] | 14 / 7 |
| single | hybrid_rerank - hybrid_rerank@tune_v1ctrl | recall_at_5 | +0.0300 | [-0.0400, +0.1100] | 4 / 2 |
| single | hybrid_rerank - hybrid_rerank@tune_v1ctrl | mrr_at_10 | +0.0106 | [-0.0225, +0.0441] | 10 / 6 |
