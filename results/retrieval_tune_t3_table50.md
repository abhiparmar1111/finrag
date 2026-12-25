# Retrieval results: tune_t3_table50

Commit `a856c37`; page-level metrics.
Reranker `Xenova/ms-marco-MiniLM-L-6-v2`; candidate pool 30.

## All questions (50 per row)

| Scope | Setup | Recall@5 | Recall@10 | MRR@10 | Pool recall | Routed | p50 ms | p95 ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| single | dense_rerank | 0.560 | 0.760 | 0.456 | 0.820 | 0.00 | 2500 | 2912 |
| single | dense_rerank_table | 0.550 | 0.750 | 0.453 | 0.920 | 0.90 | 5176 | 6807 |
| all | dense_rerank | 0.430 | 0.540 | 0.350 | 0.640 | 0.00 | 2520 | 3116 |
| all | dense_rerank_table | 0.420 | 0.510 | 0.333 | 0.810 | 0.90 | 5630 | 7732 |

## Numeric questions, hand-labelled (42 per row)

| Scope | Setup | Recall@5 | Recall@10 | MRR@10 | Pool recall | Routed | p50 ms | p95 ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| single | dense_rerank | 0.548 | 0.762 | 0.448 | 0.833 | 0.00 | 2506 | 2912 |
| single | dense_rerank_table | 0.536 | 0.750 | 0.444 | 0.952 | 1.00 | 5247 | 6807 |
| all | dense_rerank | 0.393 | 0.500 | 0.336 | 0.619 | 0.00 | 2545 | 3071 |
| all | dense_rerank_table | 0.381 | 0.464 | 0.315 | 0.821 | 1.00 | 5678 | 7732 |
