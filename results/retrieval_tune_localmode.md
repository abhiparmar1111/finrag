# Retrieval results: tune_localmode

Commit `c84fc62-dirty`; page-level metrics.
Reranker `Xenova/ms-marco-MiniLM-L-6-v2`; candidate pool 30.

## All questions (50 per row)

| Scope | Setup | Recall@5 | Recall@10 | MRR@10 | Pool recall | Routed | p50 ms | p95 ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| single | dense | 0.500 | 0.620 | 0.418 | 0.820 | 0.00 | 791 | 1121 |
| single | dense_rerank | 0.560 | 0.760 | 0.456 | 0.820 | 0.00 | 3549 | 4509 |
| all | dense | 0.350 | 0.450 | 0.298 | 0.640 | 0.00 | 257 | 462 |
| all | dense_rerank | 0.430 | 0.540 | 0.350 | 0.640 | 0.00 | 3218 | 4143 |

## Numeric questions, hand-labelled (42 per row)

| Scope | Setup | Recall@5 | Recall@10 | MRR@10 | Pool recall | Routed | p50 ms | p95 ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| single | dense | 0.476 | 0.619 | 0.390 | 0.833 | 0.00 | 786 | 1033 |
| single | dense_rerank | 0.548 | 0.762 | 0.448 | 0.833 | 0.00 | 3507 | 4407 |
| all | dense | 0.298 | 0.417 | 0.271 | 0.619 | 0.00 | 255 | 462 |
| all | dense_rerank | 0.393 | 0.500 | 0.336 | 0.619 | 0.00 | 3217 | 4143 |
