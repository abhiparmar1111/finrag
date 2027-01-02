# Retrieval comparisons: tune_v2 vs tune_v1ctrl (numeric questions)

Data from commit `873f276-dirty` vs `873f276`; comparisons computed at `873f276-dirty`.

Positive differences favour setup A; negative differences favour setup B.

| Scope | A - B | Metric | Diff | 95% CI | Wins / losses |
|---|---|---|---:|---:|---:|
| all | bm25 - bm25@tune_v1ctrl | recall_at_5 | +0.0714 | [+0.0000, +0.1667] | 3 / 0 |
| all | bm25 - bm25@tune_v1ctrl | mrr_at_10 | +0.0304 | [+0.0078, +0.0564] | 8 / 1 |
| all | dense - dense@tune_v1ctrl | recall_at_5 | +0.0476 | [-0.0357, +0.1429] | 4 / 1 |
| all | dense - dense@tune_v1ctrl | mrr_at_10 | +0.0535 | [-0.0196, +0.1345] | 10 / 6 |
| all | dense_rerank - dense_rerank@tune_v1ctrl | recall_at_5 | +0.0595 | [-0.0238, +0.1548] | 5 / 3 |
| all | dense_rerank - dense_rerank@tune_v1ctrl | mrr_at_10 | +0.0382 | [-0.0449, +0.1231] | 12 / 8 |
| all | hybrid - hybrid@tune_v1ctrl | recall_at_5 | +0.1310 | [+0.0476, +0.2381] | 7 / 0 |
| all | hybrid - hybrid@tune_v1ctrl | mrr_at_10 | +0.0688 | [+0.0034, +0.1340] | 11 / 3 |
| all | hybrid_rerank - hybrid_rerank@tune_v1ctrl | recall_at_5 | +0.0952 | [-0.0119, +0.2024] | 6 / 1 |
| all | hybrid_rerank - hybrid_rerank@tune_v1ctrl | mrr_at_10 | +0.0701 | [-0.0029, +0.1493] | 11 / 3 |
| single | bm25 - bm25@tune_v1ctrl | recall_at_5 | +0.0952 | [+0.0119, +0.2024] | 5 / 1 |
| single | bm25 - bm25@tune_v1ctrl | mrr_at_10 | +0.0149 | [-0.0188, +0.0423] | 11 / 2 |
| single | dense - dense@tune_v1ctrl | recall_at_5 | +0.0000 | [-0.1190, +0.1190] | 4 / 4 |
| single | dense - dense@tune_v1ctrl | mrr_at_10 | +0.0925 | [+0.0150, +0.1825] | 12 / 9 |
| single | dense_rerank - dense_rerank@tune_v1ctrl | recall_at_5 | +0.0476 | [-0.0476, +0.1429] | 5 / 2 |
| single | dense_rerank - dense_rerank@tune_v1ctrl | mrr_at_10 | +0.0262 | [-0.0409, +0.0952] | 11 / 7 |
| single | hybrid - hybrid@tune_v1ctrl | recall_at_5 | +0.0833 | [-0.0357, +0.2024] | 8 / 2 |
| single | hybrid - hybrid@tune_v1ctrl | mrr_at_10 | +0.0759 | [+0.0041, +0.1573] | 13 / 5 |
| single | hybrid_rerank - hybrid_rerank@tune_v1ctrl | recall_at_5 | +0.0357 | [-0.0476, +0.1310] | 4 / 2 |
| single | hybrid_rerank - hybrid_rerank@tune_v1ctrl | mrr_at_10 | +0.0231 | [-0.0029, +0.0556] | 9 / 4 |
