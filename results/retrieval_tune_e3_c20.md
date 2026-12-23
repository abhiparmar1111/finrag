# Retrieval results: tune_e3_c20

Commit `ab54163`; 50 questions per row; page-level metrics.
Reranker `Xenova/ms-marco-MiniLM-L-6-v2`; candidate pool 20.

| Scope | Setup | Recall@5 | Recall@10 | MRR@10 | Pool recall | p50 ms | p95 ms |
| --- | --- | --- | --- | --- | --- | --- | --- |
| single | dense | 0.500 | 0.620 | 0.418 | 0.720 | 28 | 60 |
| single | dense_rerank | 0.560 | 0.720 | 0.461 | 0.720 | 1533 | 1963 |
| all | dense | 0.350 | 0.430 | 0.296 | 0.490 | 31 | 70 |
| all | dense_rerank | 0.380 | 0.430 | 0.323 | 0.490 | 1575 | 1967 |
