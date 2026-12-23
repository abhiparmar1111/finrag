# Retrieval results: report_final

Commit `e3b2e1e`; 100 questions per row; page-level metrics.
Reranker `Xenova/ms-marco-MiniLM-L-6-v2`; candidate pool 30.

| Scope | Setup | Recall@5 | Recall@10 | MRR@10 | Pool recall | p50 ms | p95 ms |
| --- | --- | --- | --- | --- | --- | --- | --- |
| single | bm25 | 0.310 | 0.405 | 0.247 | 0.560 | 17 | 26 |
| single | dense | 0.455 | 0.628 | 0.328 | 0.737 | 31 | 63 |
| single | hybrid | 0.480 | 0.550 | 0.343 | 0.698 | 30 | 51 |
| single | hybrid_rerank | 0.495 | 0.575 | 0.327 | 0.698 | 2453 | 2811 |
| single | dense_rerank | 0.510 | 0.605 | 0.357 | 0.737 | 2450 | 2823 |
| all | bm25 | 0.160 | 0.220 | 0.130 | 0.305 | 13 | 19 |
| all | dense | 0.310 | 0.415 | 0.202 | 0.575 | 32 | 54 |
| all | hybrid | 0.325 | 0.405 | 0.223 | 0.505 | 31 | 50 |
| all | hybrid_rerank | 0.335 | 0.445 | 0.241 | 0.505 | 2462 | 2835 |
| all | dense_rerank | 0.355 | 0.445 | 0.249 | 0.575 | 2439 | 2792 |
