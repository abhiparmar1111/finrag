# Retrieval results: report_v2

Commit `07b7a45`; page-level metrics.
Reranker `Xenova/ms-marco-MiniLM-L-6-v2`; candidate pool 30.

## All questions (100 per row)

| Scope | Setup | Recall@5 | Recall@10 | MRR@10 | Pool recall | Routed | p50 ms | p95 ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| single | dense_rerank | 0.535 | 0.668 | 0.385 | 0.792 | 0.00 | 2687 | 3344 |
| single | hybrid_rerank | 0.530 | 0.575 | 0.351 | 0.750 | 0.00 | 2727 | 3189 |
| all | dense_rerank | 0.450 | 0.545 | 0.296 | 0.665 | 0.00 | 2688 | 3233 |
| all | hybrid_rerank | 0.430 | 0.515 | 0.290 | 0.585 | 0.00 | 2704 | 3217 |

## Numeric questions, hand-labelled (77 per row)

| Scope | Setup | Recall@5 | Recall@10 | MRR@10 | Pool recall | Routed | p50 ms | p95 ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| single | dense_rerank | 0.519 | 0.680 | 0.368 | 0.827 | 0.00 | 2728 | 3535 |
| single | hybrid_rerank | 0.494 | 0.545 | 0.324 | 0.773 | 0.00 | 2760 | 3351 |
| all | dense_rerank | 0.422 | 0.545 | 0.277 | 0.688 | 0.00 | 2726 | 3350 |
| all | hybrid_rerank | 0.416 | 0.506 | 0.269 | 0.597 | 0.00 | 2731 | 3245 |
