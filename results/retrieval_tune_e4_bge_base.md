# Retrieval results: tune_e4_bge_base

Commit `d39d11b`; 50 questions per row; page-level metrics.
Reranker `BAAI/bge-reranker-base`; candidate pool 30.

| Scope | Setup | Recall@5 | Recall@10 | MRR@10 | Pool recall | p50 ms | p95 ms |
| --- | --- | --- | --- | --- | --- | --- | --- |
| single | dense | 0.500 | 0.620 | 0.418 | 0.820 | 64 | 267 |
| single | dense_rerank | 0.610 | 0.700 | 0.389 | 0.820 | 17729 | 25037 |
| all | dense | 0.350 | 0.450 | 0.298 | 0.640 | 56 | 315 |
| all | dense_rerank | 0.440 | 0.560 | 0.347 | 0.640 | 18237 | 24635 |
