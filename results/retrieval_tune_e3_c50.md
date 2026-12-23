# Retrieval results: tune_e3_c50

Commit `ab54163-dirty`; 50 questions per row; page-level metrics.
Reranker `Xenova/ms-marco-MiniLM-L-6-v2`; candidate pool 50.

| Scope | Setup | Recall@5 | Recall@10 | MRR@10 | Pool recall | p50 ms | p95 ms |
| --- | --- | --- | --- | --- | --- | --- | --- |
| single | dense | 0.500 | 0.620 | 0.418 | 0.870 | 30 | 47 |
| single | dense_rerank | 0.590 | 0.710 | 0.461 | 0.870 | 3905 | 4496 |
| all | dense | 0.350 | 0.450 | 0.298 | 0.750 | 32 | 56 |
| all | dense_rerank | 0.420 | 0.540 | 0.324 | 0.750 | 3868 | 4732 |
