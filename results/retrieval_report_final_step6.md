# Retrieval results: report_final_step6

Commit `44f626d`; page-level metrics.
Reranker `Xenova/ms-marco-MiniLM-L-6-v2`; candidate pool 30.

## All questions (100 per row)

| Scope | Setup | Recall@5 | Recall@10 | MRR@10 | Pool recall | Routed | p50 ms | p95 ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| single | bm25 | 0.310 | 0.405 | 0.247 | 0.560 | 0.00 | 15 | 20 |
| single | dense | 0.455 | 0.628 | 0.328 | 0.737 | 0.00 | 29 | 65 |
| single | hybrid | 0.480 | 0.550 | 0.343 | 0.698 | 0.00 | 29 | 51 |
| single | hybrid_rerank | 0.495 | 0.575 | 0.327 | 0.698 | 0.00 | 2407 | 2950 |
| single | hybrid_rerank_table | 0.495 | 0.575 | 0.327 | 0.748 | 0.78 | 2511 | 3346 |
| single | dense_rerank | 0.510 | 0.605 | 0.357 | 0.737 | 0.00 | 2404 | 3117 |
| single | dense_rerank_table | 0.510 | 0.605 | 0.357 | 0.747 | 0.78 | 2426 | 3058 |
| all | bm25 | 0.160 | 0.220 | 0.130 | 0.305 | 0.00 | 12 | 16 |
| all | dense | 0.310 | 0.415 | 0.202 | 0.575 | 0.00 | 32 | 56 |
| all | hybrid | 0.325 | 0.405 | 0.223 | 0.505 | 0.00 | 32 | 51 |
| all | hybrid_rerank | 0.335 | 0.445 | 0.241 | 0.505 | 0.00 | 2416 | 2984 |
| all | hybrid_rerank_table | 0.335 | 0.435 | 0.240 | 0.550 | 0.78 | 2562 | 3648 |
| all | dense_rerank | 0.355 | 0.445 | 0.249 | 0.575 | 0.00 | 2416 | 2907 |
| all | dense_rerank_table | 0.355 | 0.445 | 0.249 | 0.590 | 0.78 | 2468 | 3504 |

## Numeric questions, hand-labelled (77 per row)

| Scope | Setup | Recall@5 | Recall@10 | MRR@10 | Pool recall | Routed | p50 ms | p95 ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| single | bm25 | 0.273 | 0.370 | 0.204 | 0.545 | 0.00 | 15 | 22 |
| single | dense | 0.455 | 0.628 | 0.315 | 0.729 | 0.00 | 33 | 67 |
| single | hybrid | 0.455 | 0.539 | 0.321 | 0.693 | 0.00 | 30 | 61 |
| single | hybrid_rerank | 0.448 | 0.532 | 0.293 | 0.693 | 0.00 | 2428 | 3053 |
| single | hybrid_rerank_table | 0.448 | 0.532 | 0.293 | 0.758 | 0.91 | 2562 | 3514 |
| single | dense_rerank | 0.461 | 0.571 | 0.320 | 0.729 | 0.00 | 2442 | 3193 |
| single | dense_rerank_table | 0.461 | 0.571 | 0.320 | 0.742 | 0.91 | 2473 | 3438 |
| all | bm25 | 0.104 | 0.169 | 0.087 | 0.266 | 0.00 | 12 | 17 |
| all | dense | 0.292 | 0.416 | 0.184 | 0.558 | 0.00 | 34 | 64 |
| all | hybrid | 0.279 | 0.364 | 0.193 | 0.494 | 0.00 | 35 | 60 |
| all | hybrid_rerank | 0.279 | 0.416 | 0.198 | 0.494 | 0.00 | 2462 | 3354 |
| all | hybrid_rerank_table | 0.279 | 0.403 | 0.196 | 0.552 | 0.91 | 2695 | 3864 |
| all | dense_rerank | 0.299 | 0.403 | 0.200 | 0.558 | 0.00 | 2451 | 2931 |
| all | dense_rerank_table | 0.299 | 0.403 | 0.200 | 0.578 | 0.91 | 2552 | 3576 |
