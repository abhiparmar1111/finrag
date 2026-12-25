# Retrieval results: tune_t1_table_route

Commit `1e9792a`; page-level metrics.
Reranker `Xenova/ms-marco-MiniLM-L-6-v2`; candidate pool 30.

## All questions (50 per row)

| Scope | Setup | Recall@5 | Recall@10 | MRR@10 | Pool recall | Routed | p50 ms | p95 ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| single | dense_rerank | 0.560 | 0.760 | 0.456 | 0.820 | 0.00 | 2587 | 3287 |
| single | dense_rerank_table | 0.560 | 0.780 | 0.461 | 0.830 | 0.90 | 2636 | 3713 |
| single | dense_rerank_table_all | 0.560 | 0.780 | 0.461 | 0.830 | 1.00 | 2595 | 3691 |
| single | hybrid_rerank | 0.540 | 0.670 | 0.466 | 0.780 | 0.00 | 2576 | 3128 |
| single | hybrid_rerank_table | 0.540 | 0.670 | 0.465 | 0.800 | 0.90 | 2796 | 4006 |
| all | dense_rerank | 0.430 | 0.540 | 0.350 | 0.640 | 0.00 | 2537 | 3516 |
| all | dense_rerank_table | 0.430 | 0.540 | 0.350 | 0.640 | 0.90 | 2748 | 4158 |
| all | dense_rerank_table_all | 0.430 | 0.540 | 0.350 | 0.640 | 1.00 | 2744 | 4079 |
| all | hybrid_rerank | 0.350 | 0.430 | 0.313 | 0.520 | 0.00 | 2616 | 3260 |
| all | hybrid_rerank_table | 0.350 | 0.430 | 0.311 | 0.520 | 0.90 | 2938 | 3919 |

## Numeric questions, hand-labelled (42 per row)

| Scope | Setup | Recall@5 | Recall@10 | MRR@10 | Pool recall | Routed | p50 ms | p95 ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| single | dense_rerank | 0.548 | 0.762 | 0.448 | 0.833 | 0.00 | 2595 | 3152 |
| single | dense_rerank_table | 0.548 | 0.786 | 0.454 | 0.845 | 1.00 | 2648 | 3713 |
| single | dense_rerank_table_all | 0.548 | 0.786 | 0.454 | 0.845 | 1.00 | 2637 | 3691 |
| single | hybrid_rerank | 0.512 | 0.667 | 0.440 | 0.774 | 0.00 | 2628 | 3111 |
| single | hybrid_rerank_table | 0.512 | 0.667 | 0.438 | 0.798 | 1.00 | 2842 | 4006 |
| all | dense_rerank | 0.393 | 0.500 | 0.336 | 0.619 | 0.00 | 2533 | 3516 |
| all | dense_rerank_table | 0.393 | 0.500 | 0.336 | 0.619 | 1.00 | 2794 | 4114 |
| all | dense_rerank_table_all | 0.393 | 0.500 | 0.336 | 0.619 | 1.00 | 2731 | 3960 |
| all | hybrid_rerank | 0.298 | 0.369 | 0.292 | 0.476 | 0.00 | 2583 | 3260 |
| all | hybrid_rerank_table | 0.298 | 0.369 | 0.290 | 0.476 | 1.00 | 2950 | 3919 |
| single | dense_rerank | 0.560 | 0.760 | 0.456 | 0.820 | 2587 | 3287 |
| single | dense_rerank_table | 0.560 | 0.780 | 0.461 | 0.830 | 2636 | 3713 |
| single | dense_rerank_table_all | 0.560 | 0.780 | 0.461 | 0.830 | 2595 | 3691 |
| single | hybrid_rerank | 0.540 | 0.670 | 0.466 | 0.780 | 2576 | 3128 |
| single | hybrid_rerank_table | 0.540 | 0.670 | 0.465 | 0.800 | 2796 | 4006 |
| all | dense_rerank | 0.430 | 0.540 | 0.350 | 0.640 | 2537 | 3516 |
| all | dense_rerank_table | 0.430 | 0.540 | 0.350 | 0.640 | 2748 | 4158 |
| all | dense_rerank_table_all | 0.430 | 0.540 | 0.350 | 0.640 | 2744 | 4079 |
| all | hybrid_rerank | 0.350 | 0.430 | 0.313 | 0.520 | 2616 | 3260 |
| all | hybrid_rerank_table | 0.350 | 0.430 | 0.311 | 0.520 | 2938 | 3919 |
